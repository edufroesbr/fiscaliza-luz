"""Imagens que acompanham o chamado: foto de satélite com os postes e o brilho antes e depois."""

import io
import math
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
import requests
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from rasterio.warp import Resampling, reproject, transform, transform_bounds
from rasterio.windows import from_bounds

from . import fontes

ESRI = "https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer"
NIVEIS = (18, 17)  # aproximação dos blocos da Esri: cerca de 0,6 e 1,2 m por pixel
SENTINEL = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
CEU_LIMPO = (2, 4, 5, 6, 7, 11)  # classes da máscara de cena do Sentinel-2 sem nuvem nem sombra
VERMELHO, AMARELO = "#ff3b30", "#ffd60a"


def quadricula(lat: float, lon: float) -> tuple[int, str, str]:
    """Quadrícula MGRS de 100 km que contém o ponto: (22, "L", "HH")."""
    zona = int((lon + 180) // 6) + 1
    faixa = "CDEFGHJKLMNPQRSTUVWX"[min(int((lat + 80) // 8), 19)]
    xs, ys = transform("EPSG:4326", f"EPSG:{(32700 if lat < 0 else 32600) + zona}", [lon], [lat])
    coluna = ("STUVWXYZ", "ABCDEFGH", "JKLMNPQR")[zona % 3][int(xs[0] // 100_000) - 1]
    linha = "ABCDEFGHJKLMNPQRSTUV"[(int(ys[0] // 100_000) + (5 if zona % 2 == 0 else 0)) % 20]
    return zona, faixa, coluna + linha


def _cenas(lat: float, lon: float, dias: int):
    """Endereços das cenas do Sentinel-2 sobre o ponto, da mais recente para a mais antiga."""
    zona, _, quadrado = quadricula(lat, lon)
    # Perto da divisa entre faixas, a cena pode levar a letra da faixa vizinha.
    faixas = sorted({quadricula(lat + d, lon)[1] for d in (-1, 0, 1)})
    hoje = date.today()
    meses = sorted({((d := hoje - timedelta(days=n)).year, d.month) for n in range(dias)}, reverse=True)
    for ano, mes in meses:
        cenas = []
        for faixa in faixas:
            prefixo = f"sentinel-s2-l2a-cogs/{zona}/{faixa}/{quadrado}/{ano}/{mes}/"
            r = requests.get(SENTINEL, params={"list-type": "2", "delimiter": "/", "prefix": prefixo}, timeout=30)
            r.raise_for_status()
            cenas += re.findall(rf"<Prefix>({re.escape(prefixo)}[^<]+)/</Prefix>", r.text)
        yield from sorted(cenas, key=lambda c: c.split("_")[-3], reverse=True)


def foto_diurna(limites: tuple[float, float, float, float], dias: int = 150):
    """Recorte sem nuvens mais recente: (imagem RGB, data) ou None. `limites` = oeste, sul, leste, norte."""
    oeste, sul, leste, norte = limites
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        for cena in _cenas((sul + norte) / 2, (oeste + leste) / 2, dias):
            base = f"/vsicurl/{SENTINEL}/{cena}"
            try:
                with rasterio.open(f"{base}/SCL.tif") as ds:
                    janela = from_bounds(*transform_bounds("EPSG:4326", ds.crs, *limites), ds.transform)
                    classes = ds.read(1, window=janela, boundless=True, fill_value=0)
                if not classes.size or np.isin(classes, CEU_LIMPO).mean() < 0.97:
                    continue
                largura = 900
                altura = round(largura * (norte - sul) / ((leste - oeste) * math.cos(math.radians(sul))))
                saida = np.zeros((3, altura, largura), "uint8")
                destino = rasterio.transform.from_bounds(*limites, largura, altura)
                with rasterio.open(f"{base}/TCI.tif") as ds:
                    janela = from_bounds(*transform_bounds("EPSG:4326", ds.crs, *limites), ds.transform)
                    janela = janela.round_offsets().round_lengths()
                    reproject(
                        ds.read(window=janela, boundless=True),
                        saida,
                        src_transform=ds.window_transform(janela),
                        src_crs=ds.crs,
                        dst_transform=destino,
                        dst_crs="EPSG:4326",
                        resampling=Resampling.cubic,
                    )
            except rasterio.errors.RasterioError:
                continue
            d = cena.split("_")[-3]
            return np.moveaxis(saida, 0, -1), date(int(d[:4]), int(d[4:6]), int(d[6:8]))
    return None


def foto_nitida(limites: tuple[float, float, float, float]):
    """Imagem aérea da Esri: (imagem, data ou None), ou None se falhar em todos os níveis."""
    return next((f for n in NIVEIS if (f := _foto_esri(limites, n))), None)


def _sem_dados(bloco: np.ndarray) -> bool:
    """Bloco cinza que o serviço devolve onde não tem imagem naquele nível."""
    # Fundo uniforme com um texto claro; foto de verdade varia de pixel a pixel.
    return bool((np.abs(bloco.astype(int) - 204).max(axis=2) <= 3).mean() > 0.8)


def _foto_esri(limites: tuple[float, float, float, float], nivel: int):
    oeste, sul, leste, norte = limites

    def posicao(lon: float, lat: float) -> tuple[float, float]:
        """Posição em pixels no mosaico mundial do nível pedido."""
        mundo = 256 * 2**nivel
        y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) / math.pi
        return (lon + 180) / 360 * mundo, (1 - y) / 2 * mundo

    (x0, y0), (x1, y1) = posicao(oeste, norte), posicao(leste, sul)
    colunas = range(int(x0 // 256), int(x1 // 256) + 1)
    linhas = range(int(y0 // 256), int(y1 // 256) + 1)

    def bloco(posicao: tuple[int, int]) -> np.ndarray:
        for tentativa in range(3):
            try:
                r = requests.get(f"{ESRI}/tile/{nivel}/{posicao[0]}/{posicao[1]}", timeout=20)
                r.raise_for_status()
                return plt.imread(io.BytesIO(r.content), format="jpg")[..., :3]
            except (requests.RequestException, OSError, ValueError, SyntaxError):
                if tentativa == 2:
                    raise

    try:
        with ThreadPoolExecutor(8) as grupo:
            blocos = list(grupo.map(bloco, [(y, x) for y in linhas for x in colunas]))
    except (requests.RequestException, OSError, ValueError, SyntaxError):
        return None
    if any(_sem_dados(b) for b in blocos):
        return None
    n = len(colunas)
    mosaico = np.vstack([np.hstack(blocos[i : i + n]) for i in range(0, len(blocos), n)])
    a, b = round(y0) - linhas[0] * 256, round(x0) - colunas[0] * 256
    foto = mosaico[a : a + round(y1 - y0), b : b + round(x1 - x0)]
    try:
        r = requests.get(
            f"{ESRI}/identify",
            params={"geometry": f"{(oeste + leste) / 2},{(sul + norte) / 2}", "geometryType": "esriGeometryPoint"}
            | {"sr": 4326, "layers": "all", "tolerance": 1, "mapExtent": f"{oeste},{sul},{leste},{norte}", "f": "json"}
            | {"imageDisplay": f"{foto.shape[1]},{foto.shape[0]},96", "returnGeometry": "false"},
            timeout=30,
        )
        datas = [x["attributes"].get("DATE (YYYYMMDD)") for x in r.json()["results"]]
        data = datetime.strptime(next(d for d in datas if d and d.isdigit()), "%Y%m%d").date()
    except (requests.RequestException, ValueError, KeyError, StopIteration):
        data = None
    return foto, data


def _celula(pixel: str) -> tuple[float, float]:
    """Canto noroeste (lon, lat) do pixel."""
    linha, coluna = map(int, pixel.split(","))
    return fontes.OESTE + coluna * fontes.RES, fontes.NORTE - linha * fontes.RES


def _moldura(eixo, limites):
    oeste, sul, leste, norte = limites
    eixo.set(xlim=(oeste, leste), ylim=(sul, norte), xticks=[], yticks=[])
    eixo.set_aspect(1 / math.cos(math.radians((sul + norte) / 2)))


def _area(pixels: list[str], margem: float) -> tuple[float, float, float, float]:
    cantos = [_celula(p) for p in pixels]
    return (
        min(x for x, _ in cantos) - margem,
        min(y for _, y in cantos) - fontes.RES - margem,
        max(x for x, _ in cantos) + fontes.RES + margem,
        max(y for _, y in cantos) + margem,
    )


def mapa_dos_postes(destino: Path, pixels: list[str], na_area: list[tuple], em_volta: list[tuple]) -> date | None:
    """Foto diurna com a área em alerta e os postes (lat, lon). Devolve a data da foto."""
    limites = _area(pixels, fontes.RES * 0.45)
    foto = foto_nitida(limites)
    fonte = "Esri, Vantor, Earthstar Geographics"
    if foto is None:
        foto, fonte = foto_diurna(limites), "Copernicus Sentinel-2"
    oeste, sul, leste, norte = limites
    fig, eixo = plt.subplots(figsize=(10, 10.7), dpi=170)
    if foto:
        eixo.imshow(foto[0], extent=(oeste, leste, sul, norte), interpolation="bilinear")
    else:
        eixo.set_facecolor("#333333")
    for p in pixels:
        x, y = _celula(p)
        eixo.add_patch(Rectangle((x, y - fontes.RES), fontes.RES, fontes.RES, fill=False, ec=VERMELHO, lw=2.5))
    if em_volta:
        eixo.scatter(*zip(*((b, a) for a, b in em_volta)), s=22, c="white", ec="black", lw=0.8)
    if na_area:
        eixo.scatter(*zip(*((b, a) for a, b in na_area)), s=70, c=AMARELO, ec="black", lw=1.2)
    _moldura(eixo, limites)
    metros = 100
    grau = metros / (111_320 * math.cos(math.radians(sul)))
    x0, y0 = oeste + (leste - oeste) * 0.04, sul + (norte - sul) * 0.04
    eixo.plot([x0, x0 + grau], [y0, y0], c="black", lw=6, solid_capstyle="butt")
    eixo.plot([x0, x0 + grau], [y0, y0], c="white", lw=3, solid_capstyle="butt")
    eixo.annotate(
        "100 m", (x0, y0), (0, 9), textcoords="offset points", fontsize=10, weight="bold", bbox={"fc": "white", "ec": "none", "pad": 2}
    )

    def marca(cor, tamanho):
        return Line2D([], [], ls="", marker="o", mfc=cor, mec="black", ms=tamanho)

    eixo.legend(
        [Line2D([], [], c=VERMELHO, lw=2.5), marca(AMARELO, 7), marca("white", 4)],
        ["Área com queda de brilho", "Postes a vistoriar", "Outros postes"],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.01),
        ncol=3,
        frameon=False,
    )
    rodape = "Postes: ANEEL (BDGD)."
    if foto:
        quando = f", {foto[1]:%d/%m/%Y}" if foto[1] else ""
        rodape = f"Foto: {fonte}{quando}. " + rodape
    eixo.annotate(
        rodape, (0.5, 0), (0, -42), xycoords="axes fraction", textcoords="offset points", ha="center",
        fontsize=8, color="#555555",
    )
    fig.savefig(destino, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return foto[1] if foto else None


def antes_e_depois(
    destino: Path, pixels: list[str], antes: np.ndarray, depois: np.ndarray, j: fontes.Janela, queda: float
):
    """Brilho noturno típico dos 90 dias e das últimas noites limpas, na mesma escala."""
    limites = _area(pixels, fontes.RES * 4)
    extensao = (j.oeste, j.oeste + j.largura * fontes.RES, j.norte - j.altura * fontes.RES, j.norte)
    linhas = slice(max(0, round((j.norte - limites[3]) / fontes.RES)), round((j.norte - limites[1]) / fontes.RES))
    colunas = slice(max(0, round((limites[0] - j.oeste) / fontes.RES)), round((limites[2] - j.oeste) / fontes.RES))
    vista = antes[linhas, colunas]
    maximo = float(np.nanpercentile(vista, 98)) if np.isfinite(vista).any() else 1.0
    fig, eixos = plt.subplots(1, 2, figsize=(10, 5.4), dpi=130, layout="constrained")
    for eixo, dado, titulo in zip(eixos, (antes, depois), ("Noites anteriores", "Últimas noites limpas")):
        eixo.set_facecolor("#777777")
        img = eixo.imshow(dado, extent=extensao, cmap="inferno", vmin=0, vmax=maximo, interpolation="nearest")
        for p in pixels:
            x, y = _celula(p)
            eixo.add_patch(Rectangle((x, y - fontes.RES), fontes.RES, fontes.RES, fill=False, ec="#00e5ff", lw=2.5))
        eixo.set_title(titulo, fontsize=12)
        _moldura(eixo, limites)
    fig.colorbar(img, ax=eixos, shrink=0.8, label="Brilho, corrigido pelo da cidade (nW/cm²/sr)")
    fig.suptitle(f"Queda de {queda:.0f}% na área marcada", fontsize=13, weight="bold")
    fig.supxlabel("Satélites NOAA-20 e NOAA-21 (VIIRS). Cinza: sem medição.", fontsize=8, color="#555555")
    fig.savefig(destino, facecolor="white")
    plt.close(fig)
