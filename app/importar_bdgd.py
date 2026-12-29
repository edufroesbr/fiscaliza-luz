"""Importa os pontos de iluminação pública da BDGD, a base geográfica publicada pela ANEEL.

Uso: python -m app.importar_bdgd arquivo.gdb.zip
     python -m app.importar_bdgd --brasilia     (baixa a base de Brasília, cerca de 380 MB)
"""

import argparse
import shutil
import struct
import urllib.request

import numpy as np
from pyogrio.raw import read

from . import chamados
from .fontes import CACHE

# Neoenergia Brasília, posição de 31/12/2025, versão publicada em agosto de 2026.
BRASILIA = "https://www.arcgis.com/sharing/rest/content/items/b6bfc6df4fb44fb393a0c026cf688ced/data"


def ponto_wkb(wkb: bytes) -> tuple[float, float]:
    """(longitude, latitude) de um ponto WKB 2D ou 3D."""
    return struct.unpack_from("<dd" if wkb[0] == 1 else ">dd", wkb, 5)


def agrupar(pips: dict[str, np.ndarray], posicoes: dict[str, bytes]) -> list[tuple]:
    """Soma, por poste, as lâmpadas ativas: (codigo, lat, lon, lampadas, watts)."""
    ativos = pips["SIT_ATIV"] == "AT"
    postes: dict[str, list] = {}
    for poste, watts in zip(pips["PN_CON"][ativos], pips["POT_LAMP"][ativos]):
        if posicoes.get(poste) is None:
            continue
        p = postes.setdefault(poste, [0, 0.0])
        p[0] += 1
        p[1] += float(watts or 0)
    saida = []
    for codigo, (lampadas, watts) in postes.items():
        lon, lat = ponto_wkb(posicoes[codigo])
        saida.append((codigo, lat, lon, lampadas, watts))
    return saida


def ler_bdgd(caminho: str) -> list[tuple]:
    # SIRGAS 2000 (EPSG:4674) e WGS 84 diferem em centímetros: dispensa reprojeção.
    _, _, geometrias, (codigos,) = read(caminho, layer="PONNOT", columns=["COD_ID"])
    meta, _, _, campos = read(caminho, layer="PIP", columns=["PN_CON", "SIT_ATIV", "POT_LAMP"])
    return agrupar(dict(zip(meta["fields"], campos)), dict(zip(codigos, geometrias)))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    origem = p.add_mutually_exclusive_group(required=True)
    origem.add_argument("arquivo", nargs="?", help="arquivo .gdb ou .gdb.zip da BDGD")
    origem.add_argument("--brasilia", action="store_true", help="baixa e importa a base de Brasília")
    args = p.parse_args()
    caminho = args.arquivo
    if args.brasilia:
        destino = CACHE / "bdgd-brasilia.gdb.zip"
        if not destino.exists():
            print("Baixando a base da ANEEL (cerca de 380 MB)…")
            CACHE.mkdir(parents=True, exist_ok=True)
            parcial = destino.with_suffix(".tmp")
            with urllib.request.urlopen(BRASILIA, timeout=60) as r, parcial.open("wb") as f:
                shutil.copyfileobj(r, f)
            parcial.replace(destino)
        caminho = str(destino)
    postes = ler_bdgd(caminho)
    r = chamados.gravar_postes(postes)
    print(f"{r['importados']} postes importados, com {sum(x[3] for x in postes)} lâmpadas ativas.")


if __name__ == "__main__":
    main()
