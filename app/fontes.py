"""Acesso às fontes públicas: acervo VIIRS no S3 e limites municipais."""

import csv
import io
import json
import math
import os
import re
import threading
import time
import urllib.request
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

# Precisa vir antes do primeiro acesso do GDAL: evita listar o bucket a cada abertura.
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("GDAL_HTTP_MULTIRANGE", "YES")
os.environ.setdefault("GDAL_HTTP_MERGE_CONSECUTIVE_RANGES", "YES")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "3")
os.environ.setdefault("GDAL_HTTP_TIMEOUT", "60")

import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from rasterio.windows import Window  # noqa: E402

S3 = "https://globalnightlight.s3.amazonaws.com"
MUNICIPIOS = "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv"
LIMITES = "https://raw.githubusercontent.com/tbrugz/geodata-br/master/geojson"
CACHE = Path(os.environ.get("ILUMINACAO_CACHE", Path(__file__).resolve().parent.parent / ".cache"))

# Grade global das composições mensais (15 segundos de arco, ~460 m no equador).
RES = 1 / 240
OESTE = -180 - RES / 2
NORTE = 75 + RES / 2
COLUNAS, LINHAS = 86400, 33601
MAX_PIXELS = 3_000_000


class ErroFonte(Exception):
    """Uma fonte externa está indisponível."""


class RegiaoInvalida(ValueError):
    """A região pedida não pode ser analisada."""


def _baixar(url: str) -> bytes:
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return r.read()
    except OSError as e:
        raise ErroFonte(f"Falha ao acessar {url.split('/')[2]}: {e}") from e


def _baixar_com_cache(url: str, nome: str) -> str:
    arquivo = CACHE / nome
    if not arquivo.exists():
        conteudo = _baixar(url)
        CACHE.mkdir(parents=True, exist_ok=True)
        temporario = arquivo.with_suffix(f".{threading.get_ident()}.tmp")
        temporario.write_bytes(conteudo)
        temporario.replace(arquivo)
    return arquivo.read_text(encoding="utf-8-sig")


# ---------- Municípios ----------


def municipios() -> list[dict]:
    estados = csv.DictReader(io.StringIO(_baixar_com_cache(f"{MUNICIPIOS}/estados.csv", "estados.csv")))
    uf = {e["codigo_uf"]: e["uf"] for e in estados}
    linhas = csv.DictReader(io.StringIO(_baixar_com_cache(f"{MUNICIPIOS}/municipios.csv", "municipios.csv")))
    return [{"id": m["codigo_ibge"], "nome": m["nome"], "uf": uf[m["codigo_uf"]]} for m in linhas]


def limite(codigo: str) -> dict | None:
    """Polígono do município, ou None se o código não estiver na base."""
    nome = f"geojs-{codigo[:2]}-mun.json"
    for f in json.loads(_baixar_com_cache(f"{LIMITES}/{nome}", nome))["features"]:
        if f["properties"]["id"] == codigo:
            return f["geometry"]
    return None


# ---------- Composições mensais ----------


@dataclass(frozen=True)
class Composicao:
    mes: str  # AAAA-MM
    versao: str  # máscara de nuvens usada pela NOAA: "vcm" ou "ecm"
    radiancia: str
    observacoes: str


_CHAVE = re.compile(
    r"composites/npp_(\d{4})(\d{2})_\w+/DNB_npp_[\d-]+_global_"
    r"(vcm|ecm)-?sl(?:corr|cfg)_v10_\w+\.(avg_rade9|n_cf)\.tif"
)


def interpretar_catalogo(chaves: list[str]) -> dict[str, Composicao]:
    """Agrupa as chaves por mês; só mantém meses com radiância e nº de observações."""
    grupos: dict[tuple[str, str], dict[str, str]] = {}
    for chave in chaves:
        if m := _CHAVE.fullmatch(chave):
            ano, mes, versao, tipo = m.groups()
            grupos.setdefault((f"{ano}-{mes}", versao), {})[tipo] = chave
    return {
        mes: Composicao(mes, versao, g["avg_rade9"], g["n_cf"])
        for (mes, versao), g in sorted(grupos.items())
        if len(g) == 2
    }


_catalogo: tuple[float, dict[str, Composicao]] | None = None


def catalogo() -> dict[str, Composicao]:
    global _catalogo
    if _catalogo and time.time() - _catalogo[0] < 24 * 3600:
        return _catalogo[1]
    ns = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}
    chaves: list[str] = []
    depois = ""
    while True:
        xml = ElementTree.fromstring(
            _baixar(f"{S3}/?list-type=2&prefix=composites/npp_&start-after={depois}")
        )
        pagina = [e.text for e in xml.findall("s:Contents/s:Key", ns)]
        chaves += pagina
        if xml.findtext("s:IsTruncated", namespaces=ns) != "true" or not pagina:
            break
        depois = pagina[-1]
    resultado = interpretar_catalogo(chaves)
    if not resultado:
        raise ErroFonte("O acervo de imagens não retornou nenhuma composição mensal.")
    _catalogo = (time.time(), resultado)
    return resultado


# ---------- Leitura das imagens ----------


@dataclass(frozen=True)
class Janela:
    coluna: int
    linha: int
    largura: int
    altura: int

    @classmethod
    def de_limites(cls, oeste: float, sul: float, leste: float, norte: float) -> "Janela":
        c0 = max(0, math.floor((oeste - OESTE) / RES))
        c1 = min(COLUNAS, math.ceil((leste - OESTE) / RES))
        l0 = max(0, math.floor((NORTE - norte) / RES))
        l1 = min(LINHAS, math.ceil((NORTE - sul) / RES))
        if c1 <= c0 or l1 <= l0:
            raise RegiaoInvalida("A região fica fora da cobertura das imagens (65°S a 75°N).")
        if (c1 - c0) * (l1 - l0) > MAX_PIXELS:
            raise RegiaoInvalida("Região grande demais. Escolha uma área menor (até cerca de 7° × 7°).")
        return cls(c0, l0, c1 - c0, l1 - l0)

    @property
    def oeste(self) -> float:
        return OESTE + self.coluna * RES

    @property
    def norte(self) -> float:
        return NORTE - self.linha * RES


_imagens: OrderedDict[tuple, np.ndarray] = OrderedDict()
_trava = threading.Lock()
_MAX_CACHE_BYTES = 256 * 1024 * 1024


def _ler(chave: str, j: Janela) -> np.ndarray:
    with _trava:
        if (chave, j) in _imagens:
            _imagens.move_to_end((chave, j))
            return _imagens[chave, j]
    try:
        with rasterio.open(f"/vsicurl/{S3}/{chave}") as d:
            dados = d.read(1, window=Window(j.coluna, j.linha, j.largura, j.altura)).astype("float32")
    except rasterio.errors.RasterioError as e:
        raise ErroFonte(f"Falha ao ler a imagem de satélite: {e}") from e
    with _trava:
        _imagens[chave, j] = dados
        while sum(a.nbytes for a in _imagens.values()) > _MAX_CACHE_BYTES and len(_imagens) > 1:
            _imagens.popitem(last=False)
    return dados


def ler_mes(comp: Composicao, j: Janela) -> tuple[np.ndarray, np.ndarray]:
    """Radiância (NaN onde não houve noite sem nuvem) e nº de noites sem nuvem."""
    observacoes = _ler(comp.observacoes, j)
    radiancia = np.where(observacoes > 0, _ler(comp.radiancia, j), np.nan).astype("float32")
    return radiancia, observacoes
