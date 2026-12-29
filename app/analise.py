"""Métricas de iluminação noturna. Funções puras, sem acesso à rede."""

import math

import numpy as np
from rasterio.features import geometry_mask
from rasterio.transform import from_origin

from .fontes import RES, Janela, RegiaoInvalida

# Limites em nW/cm²/sr. São convenções desta aplicação, não uma norma técnica.
LIMIAR_ILUMINADO = 1.0
FAIXAS = [
    ("Escuro", 0, 1),
    ("Baixa", 1, 5),
    ("Média", 5, 20),
    ("Alta", 20, 50),
    ("Muito alta", 50, math.inf),
]
MIN_NOITES = 3
MAX_PONTOS = 30


def _posicoes(coordenadas):
    if not isinstance(coordenadas, list) or not coordenadas:
        raise RegiaoInvalida("Geometria inválida.")
    if isinstance(coordenadas[0], (int, float)):
        if len(coordenadas) < 2 or not all(
            isinstance(v, (int, float)) and math.isfinite(v) for v in coordenadas[:2]
        ):
            raise RegiaoInvalida("Geometria inválida.")
        x, y = coordenadas[:2]
        if not (-180 <= x <= 180 and -90 <= y <= 90):
            raise RegiaoInvalida("Coordenadas fora do intervalo: use longitude/latitude (WGS 84).")
        yield x, y
    else:
        for c in coordenadas:
            yield from _posicoes(c)


def janela_da_geometria(geometria: dict) -> Janela:
    if geometria.get("type") not in ("Polygon", "MultiPolygon"):
        raise RegiaoInvalida("A região precisa ser um polígono (Polygon ou MultiPolygon).")
    try:
        coordenadas = geometria.get("coordinates")
        pontos = list(_posicoes(coordenadas))
        poligonos = [coordenadas] if geometria["type"] == "Polygon" else coordenadas
        if any(len(anel) < 4 for poligono in poligonos for anel in poligono):
            raise RegiaoInvalida("Geometria inválida: cada anel precisa de ao menos 4 pontos.")
    except TypeError as e:
        raise RegiaoInvalida("Geometria inválida.") from e
    except RecursionError as e:
        raise RegiaoInvalida("Geometria inválida.") from e
    xs, ys = zip(*pontos)
    return Janela.de_limites(min(xs), min(ys), max(xs), max(ys))


def mascara(geometria: dict, j: Janela) -> np.ndarray:
    """True para os pixels dentro da região."""
    transformacao = from_origin(j.oeste, j.norte, RES, RES)
    args = dict(out_shape=(j.altura, j.largura), transform=transformacao, invert=True)
    try:
        dentro = geometry_mask([geometria], **args)
        if not dentro.any():  # região menor que um pixel
            dentro = geometry_mask([geometria], all_touched=True, **args)
    except (ValueError, TypeError, IndexError) as e:
        raise RegiaoInvalida("Geometria inválida.") from e
    if not dentro.any():
        raise RegiaoInvalida("Geometria inválida ou sem área.")
    return dentro


def areas_km2(j: Janela) -> np.ndarray:
    """Área de cada pixel; diminui com a latitude."""
    latitudes = j.norte - (np.arange(j.altura) + 0.5) * RES
    lado = 6371.0088 * math.radians(RES)
    por_linha = lado**2 * np.cos(np.radians(latitudes))
    return np.repeat(por_linha[:, None], j.largura, axis=1)


def resumir(rad: np.ndarray, dentro: np.ndarray, areas: np.ndarray) -> dict | None:
    valido = dentro & np.isfinite(rad)
    if not valido.any():
        return None
    r, a = rad[valido].astype("float64"), areas[valido]
    aceso = r >= LIMIAR_ILUMINADO
    total = float(a.sum())
    return {
        "media": float((r * a).sum() / total),
        "maximo": float(r.max()),
        "area_km2": total,
        "area_iluminada_km2": float(a[aceso].sum()),
        "pct_iluminada": float(100 * a[aceso].sum() / total),
        "media_iluminada": float((r * a)[aceso].sum() / a[aceso].sum()) if aceso.any() else None,
        "pct_sem_dado": float(100 * (1 - total / areas[dentro].sum())),
    }


def faixas(rad: np.ndarray, dentro: np.ndarray, areas: np.ndarray) -> list[dict]:
    valido = dentro & np.isfinite(rad)
    total = areas[valido].sum()
    saida = []
    for nome, de, ate in FAIXAS:
        # O ruído do sensor pode gerar valores levemente negativos: contam como escuro.
        sel = valido & (rad < ate) & ((rad >= de) | (de == 0))
        km2 = float(areas[sel].sum())
        saida.append(
            {
                "nome": nome,
                "de": de,
                "ate": None if math.isinf(ate) else ate,
                "km2": km2,
                "pct": float(100 * km2 / total) if total else 0.0,
            }
        )
    return saida


def vazios(rad: np.ndarray, dentro: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Pixels bem mais escuros que o entorno (mediana 5×5) em zona claramente urbana."""
    borda = np.pad(rad, 2, constant_values=np.nan)
    entorno = np.full(rad.shape, np.nan, dtype="float32")
    # Só calcula onde pode haver entorno urbano, para não pesar em regiões extensas.
    vizinhos = np.lib.stride_tricks.sliding_window_view(borda, (5, 5))
    candidatos = dentro & np.isfinite(rad) & ((vizinhos >= 10).sum(axis=(2, 3)) >= 12)
    if candidatos.any():
        entorno[candidatos] = np.nanmedian(vizinhos[candidatos].reshape(-1, 25), axis=1)
    with np.errstate(invalid="ignore"):
        return candidatos & (entorno >= 10) & (rad < 0.4 * entorno), entorno


def razao_regional(rad: np.ndarray, antes: np.ndarray, dentro: np.ndarray) -> float:
    """Mediana de atual/anterior nos pixels iluminados: o quanto a região toda mudou."""
    with np.errstate(invalid="ignore"):
        sel = dentro & (antes >= 5) & np.isfinite(rad)
    return float(np.median(rad[sel] / antes[sel])) if sel.any() else 1.0


def perdas(rad, antes, dentro, noites, noites_antes, queda_min: float) -> np.ndarray:
    """Pixels antes iluminados cujo brilho caiu ao menos `queda_min` %.

    O brilho medido de uma cidade inteira oscila entre meses (atmosfera, calibração).
    Se a região toda caiu, exige a queda além dessa; se subiu, não facilita a detecção.
    """
    fator = min(1.0, razao_regional(rad, antes, dentro))
    with np.errstate(invalid="ignore"):
        return (
            dentro
            & (antes >= 5)
            & (noites >= MIN_NOITES)
            & (noites_antes >= MIN_NOITES)
            & (rad <= (1 - queda_min / 100) * fator * antes)
        )


def agrupar(sel: np.ndarray) -> list[np.ndarray]:
    """Componentes conexos (8 vizinhos) como listas de índices [linha, coluna]."""
    pendentes = set(map(tuple, np.argwhere(sel).tolist()))
    grupos = []
    while pendentes:
        pilha = [pendentes.pop()]
        grupo = []
        while pilha:
            y, x = pilha.pop()
            grupo.append((y, x))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    v = (y + dy, x + dx)
                    if v in pendentes:
                        pendentes.remove(v)
                        pilha.append(v)
        grupos.append(np.array(grupo))
    return grupos


def pontos_de_atencao(tipo, sel, rad, referencia, areas, j: Janela, maximo: int | None = MAX_PONTOS) -> list[dict]:
    """Agrupa pixels vizinhos e ordena pela luz que falta em relação à referência."""
    pontos = []
    for g in agrupar(sel):
        y, x = g[:, 0], g[:, 1]
        a, r, ref = areas[y, x], rad[y, x].astype("float64"), referencia[y, x].astype("float64")
        falta = (ref - r) * a
        pior = int(falta.argmax())  # sempre um pixel do próprio grupo, dentro da região
        pontos.append(
            {
                "tipo": tipo,
                "lat": round(j.norte - (int(y[pior]) + 0.5) * RES, 5),
                "lon": round(j.oeste + (int(x[pior]) + 0.5) * RES, 5),
                "km2": float(a.sum()),
                "radiancia": float((r * a).sum() / a.sum()),
                "referencia": float((ref * a).sum() / a.sum()),
                "falta": float(falta.sum()),
                "queda_pct": float(100 * falta.sum() / (ref * a).sum()),
                "pixels": [f"{j.linha + int(l)},{j.coluna + int(c)}" for l, c in g],
            }
        )
    pontos.sort(key=lambda p: -p["falta"])
    return pontos[:maximo]
