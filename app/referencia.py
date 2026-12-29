"""Referência de brilho da estação seca, usada para achar quedas menores ou antigas.

Uso: python -m app.referencia 5300108 --inicio 2026-06-01 --fim 2026-09-24

Baixa cerca de 8 GB. A NOAA só guarda a máscara de nuvens por 90 dias; aqui as nuvens
são separadas comparando o desenho das luzes de cada passagem com as composições mensais.
"""

import argparse
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from functools import partial

import numpy as np
from scipy.ndimage import uniform_filter

from . import alinhar, diario, fontes, noaa


def modelo_mensal(j: fontes.Janela, meses: int = 12) -> np.ndarray:
    """Brilho típico, sem nuvens, das composições mensais mais recentes."""
    catalogo = fontes.catalogo()
    camadas = []
    for mes in sorted(catalogo)[-meses:]:
        rad, noites = fontes.ler_mes(catalogo[mes], j)
        camadas.append(np.where(noites >= 3, rad, np.nan))
    return np.nanmedian(camadas, axis=0)


def sem_nuvens(rad: np.ndarray, modelo: np.ndarray, dentro: np.ndarray, lado: int = 9) -> np.ndarray:
    """Mantém só os trechos em que o desenho das luzes está nítido e com brilho normal."""
    valido = np.isfinite(rad) & np.isfinite(modelo)
    a, b = np.where(valido, rad, 0.0), np.where(valido, modelo, 0.0)

    def media(m):
        return uniform_filter(m.astype("float64"), lado, mode="nearest")

    with np.errstate(invalid="ignore", divide="ignore"):
        n = media(valido)
        ma, mb = media(a) / n, media(b) / n
        va, vb = media(a * a) / n - ma**2, media(b * b) / n - mb**2
        correlacao = (media(a * b) / n - ma * mb) / np.sqrt(va * vb + 1e-9)
        razao = (ma - np.nanpercentile(rad[dentro], 10)) / mb
        tipica = np.nanmedian(razao[dentro & (modelo >= 10)])
        bom = (correlacao > 0.85) & (razao > 0.6 * tipica) & (razao < 1.5 * tipica)
    return np.where(bom, rad, np.nan)


def combinar(passagens: list[np.ndarray], modelo: np.ndarray, dentro: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Mediana das passagens, sem o luar e o brilho geral da noite, e a razão local típica."""
    iluminado = dentro & (modelo >= 10)
    camadas = []
    for rad in passagens:
        if not np.isfinite(rad[iluminado]).any():
            continue
        x = sem_nuvens(rad, modelo, dentro)
        if np.isfinite(x[iluminado]).mean() > diario.COBERTURA_MIN:
            x = x - np.nanpercentile(x[dentro], 10)
            camadas.append(x / np.nanmedian(x[iluminado] / modelo[iluminado]))
    if len(camadas) < 20:
        raise SystemExit(f"Só {len(camadas)} passagens limpas: amplie o período.")
    print(f"Passagens aproveitadas: {len(camadas)}.")
    referencia = np.nanmedian(camadas, axis=0).astype("float32")
    local = np.nanmedian(alinhar.razoes(np.array(camadas), referencia), axis=0)
    return referencia, local.astype("float32")


def _noite(j: fontes.Janela, noite: date, satelite: str) -> list[np.ndarray]:
    try:
        return noaa.radiancias_brutas(satelite, noite, j)
    except (fontes.ErroFonte, OSError, KeyError):
        return []


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("codigo", help="código IBGE do município, com 7 dígitos")
    p.add_argument("--inicio", type=date.fromisoformat, required=True)
    p.add_argument("--fim", type=date.fromisoformat, required=True)
    args = p.parse_args()
    j, dentro = diario._regiao(args.codigo)
    modelo = modelo_mensal(j)
    dias = range((args.fim - args.inicio).days + 1)
    tarefas = [(args.inicio + timedelta(days=n), s) for n in dias for s in noaa.SATELITES]
    with ProcessPoolExecutor(8, mp_context=multiprocessing.get_context("spawn")) as grupo:
        passagens = [x for lote in grupo.map(partial(_noite, j), *zip(*tarefas)) for x in lote]
    diario.REFERENCIAS.mkdir(exist_ok=True)
    destino = diario.REFERENCIAS / f"{args.codigo}.npz"
    radiancia, local = combinar(passagens, modelo, dentro)
    np.savez_compressed(destino, radiancia=radiancia, local=local, periodo=f"{args.inicio} a {args.fim}")
    print(destino)


if __name__ == "__main__":
    main()
