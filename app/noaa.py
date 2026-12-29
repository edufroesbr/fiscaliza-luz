"""Passagens noturnas dos satélites NOAA-20 e NOAA-21, publicadas pela NOAA na AWS.

Cada passagem é lida direto do acervo, só nos trechos necessários, e reamostrada
para a mesma grade das composições mensais. Usa as coordenadas com correção de
relevo: sem ela, cidades altas como Brasília aparecem deslocadas.
"""

import io
import re
import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import h5py
import numpy as np
import requests
from scipy.spatial import cKDTree

from .fontes import RES, ErroFonte, Janela

SATELITES = {"n20": "j01", "n21": "j02"}
GRAUS_POR_MINUTO = 360 / 101.5  # movimento do satélite ao longo da órbita
ORBITA = timedelta(minutes=101.5)
HORA_LOCAL = 1.5  # os dois satélites passam por volta de 1h30, hora solar
LIMPO_MIN = 0.1  # abaixo disso não vale baixar a radiância
FORA = -999  # valores abaixo disso são preenchimento


@dataclass(frozen=True)
class Granulo:
    satelite: str
    inicio: datetime
    chave: str


@dataclass
class Passagem:
    satelite: str
    inicio: datetime
    radiancia: np.ndarray  # nW/cm²/sr; NaN onde há nuvem ou falta dado
    coluna: int  # posição na faixa de varredura, de 0 a 4063


def _url(satelite: str) -> str:
    return f"https://noaa-nesdis-{satelite}-pds.s3.amazonaws.com"


_local = threading.local()


def _abrir(url: str, inicio: int | None = None, tamanho: int = 0) -> bytes:
    if not hasattr(_local, "sessao"):
        _local.sessao = requests.Session()  # reaproveita a conexão entre leituras
    cabecalho = {} if inicio is None else {"Range": f"bytes={inicio}-{inicio + tamanho - 1}"}
    erro = None
    for _ in range(3):
        try:
            r = _local.sessao.get(url, headers=cabecalho, timeout=(10, 30))
            if r.status_code < 400:
                return r.content
            erro = f"resposta {r.status_code}"
            if r.status_code < 500:
                break
        except requests.RequestException as e:
            erro = e
    raise ErroFonte(f"Falha ao acessar o acervo diário da NOAA: {erro}")


class ArquivoRemoto(io.RawIOBase):
    """Arquivo só de leitura que baixa apenas os blocos pedidos."""

    def __init__(self, url: str, tamanho: int, bloco: int):
        self.BLOCO = bloco
        self.url, self.tamanho, self.posicao = url, tamanho, 0
        self.blocos: dict[int, bytes] = {}

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.posicao

    def seek(self, deslocamento, origem=0):
        self.posicao = deslocamento + (0, self.posicao, self.tamanho)[origem]
        return self.posicao

    def readinto(self, destino):
        n = min(len(destino), self.tamanho - self.posicao)
        if n <= 0:
            return 0
        a, b = self.posicao // self.BLOCO, (self.posicao + n - 1) // self.BLOCO
        faltam = [i for i in range(a, b + 1) if i not in self.blocos]
        if faltam:
            ini = faltam[0] * self.BLOCO
            fim = min((faltam[-1] + 1) * self.BLOCO, self.tamanho)
            dados = _abrir(self.url, ini, fim - ini)
            for i in range(faltam[0], faltam[-1] + 1):
                self.blocos[i] = dados[i * self.BLOCO - ini : (i + 1) * self.BLOCO - ini]
        trecho = b"".join(self.blocos[i] for i in range(a, b + 1))
        corte = self.posicao - a * self.BLOCO
        destino[:n] = trecho[corte : corte + n]
        self.posicao += n
        return n


def _listar(satelite: str, prefixo: str) -> list[tuple[str, int]]:
    itens, depois = [], ""
    while True:
        xml = _abrir(f"{_url(satelite)}/?list-type=2&prefix={prefixo}&start-after={depois}").decode()
        pagina = re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)", xml)
        itens += [(k, int(n)) for k, n in pagina if k.endswith((".h5", ".nc"))]
        if "<IsTruncated>true" not in xml or not pagina:
            return itens
        depois = pagina[-1][0]


_tamanhos: dict[str, int] = {}


def _arquivos(satelite: str, produto: str, quando: datetime) -> list[Granulo]:
    """Arquivos de um produto cujo início cai na hora de `quando`."""
    sigla, dia = SATELITES[satelite], f"{quando:%Y/%m/%d}"
    prefixo = {
        "DNB-SDR": f"VIIRS-DNB-SDR/{dia}/SVDNB_{sigla}_d{quando:%Y%m%d_t%H}",
        "DNB-GEO": f"VIIRS-DNB-GEO/{dia}/GDNBO_{sigla}_d{quando:%Y%m%d_t%H}",
        "NUVEM": f"VIIRS-JRR-CloudMask/{dia}/JRR-CloudMask_",
    }[produto]
    if produto == "NUVEM":
        # Versão e sigla do satélite fazem parte do nome: descobre antes de filtrar por hora.
        amostra = re.search(
            r"<Key>[^<]*/(JRR-CloudMask_[^_]+_[^_]+)_s",
            _abrir(f"{_url(satelite)}/?list-type=2&max-keys=1&prefix={prefixo}").decode(),
        )
        if not amostra:
            return []
        prefixo = f"VIIRS-JRR-CloudMask/{dia}/{amostra[1]}_s{quando:%Y%m%d%H}"
    por_inicio = {}
    for chave, tamanho in _listar(satelite, prefixo):
        m = re.search(r"_d(\d{8})_t(\d{6})", chave) or re.search(r"_s(\d{8})(\d{6})", chave)
        inicio = datetime.strptime(m[1] + m[2], "%Y%m%d%H%M%S")
        _tamanhos[chave] = tamanho
        por_inicio[inicio] = Granulo(satelite, inicio, chave)  # reprocessado: fica o último
    return [por_inicio[i] for i in sorted(por_inicio)]


def _abrir_h5(g: Granulo, bloco: int = 2**20) -> h5py.File:
    return h5py.File(ArquivoRemoto(f"{_url(g.satelite)}/{g.chave}", _tamanhos[g.chave], bloco), "r")


def _atributos(g: Granulo) -> dict:
    with _abrir_h5(g, 2**16) as h:
        produto = next(iter(h["Data_Products"].values()))
        a = next(v for k, v in produto.items() if "_Gran_" in k).attrs
        ler = lambda n: np.asarray(a[n]).ravel()[0]  # noqa: E731
        return {
            "noite": b"Night" in ler("N_Day_Night_Flag"),
            "nadir": float(ler("N_Nadir_Latitude_Max") + ler("N_Nadir_Latitude_Min")) / 2,
            "sul": float(ler("South_Bounding_Coordinate")),
            "norte": float(ler("North_Bounding_Coordinate")),
            "oeste": float(ler("West_Bounding_Coordinate")),
            "leste": float(ler("East_Bounding_Coordinate")),
            "contorno": np.column_stack(
                [np.ravel(a["G-Ring_Longitude"]), np.ravel(a["G-Ring_Latitude"])]
            ).astype("float64"),
        }


def toca_contorno(contorno: np.ndarray, j: Janela, folga: float = 0.4) -> bool:
    """Se algum ponto da região, com folga, cai dentro do contorno do grânulo.

    O contorno tem poucos vértices; a folga (em graus) cobre a curvatura das bordas.
    """
    sul, leste = j.norte - j.altura * RES, j.oeste + j.largura * RES
    n = max(3, int(max(leste - j.oeste, j.norte - sul) / folga) + 3)
    px, py = np.meshgrid(
        np.linspace(j.oeste - folga, leste + folga, n), np.linspace(sul - folga, j.norte + folga, n)
    )
    x, y = contorno.T
    x2, y2 = np.roll(x, -1), np.roll(y, -1)
    px, py = px[..., None], py[..., None]
    with np.errstate(divide="ignore", invalid="ignore"):
        cruza = ((y > py) != (y2 > py)) & (px < (x2 - x) * (py - y) / (y2 - y) + x)
    return bool((cruza.sum(-1) % 2 == 1).any())


def _granulos_da_noite(satelite: str, noite: date, j: Janela) -> list[list[Granulo]]:
    """Grânulos que cobrem a região, agrupados por passagem.

    Em vez de abrir todos os arquivos da noite, usa o avanço constante do satélite
    para saltar direto ao trecho da órbita que passa na latitude da região.
    """
    sul, leste = j.norte - j.altura * RES, j.oeste + j.largura * RES
    lat, lon = (j.norte + sul) / 2, (j.oeste + leste) / 2
    centro = datetime.combine(noite, datetime.min.time()) + timedelta(hours=HORA_LOCAL - lon / 15)

    listas: dict[datetime, list[Granulo]] = {}

    def vizinhos(t: datetime, n: int) -> list[Granulo]:
        todos = []
        for passo in (-1, 0, 1):
            h = (t + timedelta(minutes=10 * passo)).replace(minute=0, second=0, microsecond=0)
            if h not in listas:
                listas[h] = _arquivos(satelite, "DNB-SDR", h)
            todos += [g for g in listas[h] if g not in todos]
        proximos = [g for g in todos if abs(g.inicio - t) < timedelta(minutes=5)]
        return sorted(sorted(proximos, key=lambda g: abs(g.inicio - t))[:n], key=lambda g: g.inicio)

    lidos: dict[Granulo, dict] = {}

    def atributos(g):
        if g not in lidos:
            lidos[g] = _atributos(g)
        return lidos[g]

    # À noite estes satélites descem de norte para sul.
    t = centro
    for _ in range(5):
        g = vizinhos(t, 1)
        if not g:
            return []
        a = atributos(g[0])
        if not a["noite"]:  # está do lado diurno da órbita: meia volta
            t += ORBITA / 2
            continue
        t = g[0].inicio + timedelta(minutes=0.7 + (a["nadir"] - lat) / GRAUS_POR_MINUTO)
    passagens = []
    for orbita in (-2, -1, 0, 1):
        achados = []
        for g in vizinhos(t + orbita * ORBITA, 4):
            a = atributos(g)
            cruza_antimeridiano = a["oeste"] > a["leste"]
            if (
                a["noite"]
                and not cruza_antimeridiano
                and a["sul"] < j.norte
                and a["norte"] > sul
                and a["oeste"] < j.oeste
                and a["leste"] > leste
                and toca_contorno(a["contorno"], j)
            ):
                achados.append(g)
        if achados:
            passagens.append(achados)
    return passagens


def _par(g: Granulo, produto: str) -> Granulo | None:
    """O arquivo de outro produto que corresponde ao mesmo grânulo."""
    candidatos = _arquivos(g.satelite, produto, g.inicio)
    for c in candidatos:
        if abs((c.inicio - g.inicio).total_seconds()) <= 5:
            return c
    return None


def _recorte(lat, lon, j: Janela, margem=0.05) -> np.ndarray:
    sul, leste = j.norte - j.altura * RES, j.oeste + j.largura * RES
    return (
        (lat > sul - margem) & (lat < j.norte + margem) & (lon > j.oeste - margem) & (lon < leste + margem)
    )


def reamostrar(lat, lon, valores, j: Janela, vizinhos: int = 1, limite_km: float = 1.2) -> np.ndarray:
    """Leva pontos da faixa de varredura para a grade; NaN onde não há ponto perto."""
    saida = np.full((j.altura, j.largura), np.nan, "float32")
    if len(lat) < vizinhos:
        return saida
    meio = np.cos(np.radians(j.norte - j.altura * RES / 2))
    y = j.norte - (np.arange(j.altura) + 0.5) * RES
    x = j.oeste + (np.arange(j.largura) + 0.5) * RES
    gx, gy = np.meshgrid(x * meio, y)
    d, i = cKDTree(np.column_stack([lon * meio, lat])).query(
        np.column_stack([gx.ravel(), gy.ravel()]), k=vizinhos, distance_upper_bound=limite_km / 111.2
    )
    d, i = d.reshape(len(gx.ravel()), -1), i.reshape(len(gx.ravel()), -1)
    ok = np.isfinite(d)
    peso = np.where(ok, 1 / (d + 1e-4), 0)
    v = np.append(valores, 0)[i]
    with np.errstate(invalid="ignore", divide="ignore"):
        saida[:] = ((v * peso).sum(1) / peso.sum(1)).reshape(saida.shape)
    return saida


def ler_passagem(granulos: list[Granulo], j: Janela, vizinhos: int = 4) -> Passagem | None:
    """Radiância de uma passagem na grade da região, sem as áreas com nuvem.

    None se a NOAA ainda não publicou todos os arquivos.
    """
    pares = [(g, _par(g, "DNB-GEO"), _par(g, "NUVEM")) for g in granulos]
    if any(geo is None or cm is None for _, geo, cm in pares):
        return None
    nuvem = []
    for _, _, cm in pares:
        with _abrir_h5(cm, 2**17) as h:
            # Uma linha basta para saber em que colunas a região está.
            lons = h["Longitude"][h["Longitude"].shape[0] // 2]
            perto = np.nonzero((lons > j.oeste - 3) & (lons < j.oeste + j.largura * RES + 3))[0]
            if not len(perto):
                continue
            faixa = np.s_[:, perto[0] : perto[-1] + 1]
            lat, lon = h["Latitude"][faixa], h["Longitude"][faixa]
            dentro = _recorte(lat, lon, j)
            if dentro.any():
                mascara = h["CloudMask"][faixa][dentro]
                # 0 limpo, 1 provavelmente limpo, 2 provavelmente nublado, 3 nublado
                limpo = (mascara == 0) | (mascara == 1)
                nuvem.append((lat[dentro], lon[dentro], np.where(limpo, 0.0, 1.0)))
    if not nuvem:
        return None
    limpo = reamostrar(*map(np.concatenate, zip(*nuvem)), j) == 0
    passagem = Passagem(
        granulos[0].satelite,
        granulos[0].inicio,
        np.full((j.altura, j.largura), np.nan, "float32"),
        -1,
    )
    if limpo.mean() < LIMPO_MIN:
        return passagem  # encoberto demais: dispensa baixar a radiância
    rad, passagem.coluna = _radiancia([(g, geo) for g, geo, _ in pares], j, vizinhos)
    passagem.radiancia = np.where(limpo, rad, np.nan).astype("float32")
    return passagem


def _radiancia(pares: list[tuple[Granulo, Granulo]], j: Janela, vizinhos: int = 4) -> tuple[np.ndarray, int]:
    """Radiância na grade da região, com ou sem nuvem, e a posição na faixa de varredura."""
    pontos, colunas = [], []
    for g, geo in pares:
        with _abrir_h5(geo) as h:
            dados = next(iter(h["All_Data"].values()))
            lat, lon = dados["Latitude_TC"][:], dados["Longitude_TC"][:]
        dentro = _recorte(lat, lon, j)
        if dentro.any():
            with _abrir_h5(g) as h:
                rad = next(iter(h["All_Data"].values()))["Radiance"][:] * 1e9  # W → nW
            dentro &= rad > FORA
            pontos.append((lat[dentro], lon[dentro], rad[dentro]))
            colunas.append(np.nonzero(dentro)[1])
    if not pontos:
        return np.full((j.altura, j.largura), np.nan, "float32"), -1
    return reamostrar(*map(np.concatenate, zip(*pontos)), j, vizinhos), int(np.median(np.concatenate(colunas)))


def radiancias_brutas(satelite: str, noite: date, j: Janela) -> list[np.ndarray]:
    """Passagens da noite sem filtro de nuvem, para períodos em que a NOAA já apagou a máscara."""
    saida = []
    for granulos in _granulos_da_noite(satelite, noite, j):
        pares = [(g, geo) for g in granulos if (geo := _par(g, "DNB-GEO"))]
        rad, coluna = _radiancia(pares, j)
        if coluna >= 0:
            saida.append(rad)
    return saida


def passagens_da_noite(satelite: str, noite: date, j: Janela) -> tuple[list[Passagem], bool]:
    """Passagens da noite e se todas já estavam publicadas por completo."""
    lidas = [ler_passagem(g, j) for g in _granulos_da_noite(satelite, noite, j)]
    return [p for p in lidas if p is not None], all(p is not None for p in lidas)
