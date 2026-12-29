"""Grava os postes em blocos pequenos para a ronda no celular (docs/ronda).

Uso: python -m app.exportar_ronda
"""

import json
import math
import shutil
from collections import defaultdict
from pathlib import Path

from . import chamados

GRAUS = 0.02  # lado do bloco; o mesmo valor está em docs/ronda/ronda.js
DESTINO = Path(__file__).resolve().parent.parent / "docs" / "ronda" / "postes"


def blocos(postes) -> dict[str, list[int]]:
    """Por bloco, uma lista plana: lat, lon (em 1e-5 grau) e nº de lâmpadas de cada poste."""
    saida = defaultdict(list)
    for lat, lon, lampadas in postes:
        nome = f"{math.floor(lat / GRAUS)}_{math.floor(lon / GRAUS)}"
        saida[nome] += [round(lat * 1e5), round(lon * 1e5), lampadas or 1]
    return saida


def main():
    with chamados.conectar() as con:
        postes = [tuple(p) for p in con.execute("SELECT lat, lon, lampadas FROM postes ORDER BY lat, lon")]
    if not postes:
        raise SystemExit("Importe os postes antes: python -m app.importar_bdgd --brasilia")
    shutil.rmtree(DESTINO, ignore_errors=True)
    DESTINO.mkdir(parents=True)
    grupos = blocos(postes)
    for nome, lista in grupos.items():
        (DESTINO / f"{nome}.json").write_text(json.dumps(lista, separators=(",", ":")))
    (DESTINO / "indice.json").write_text(json.dumps(sorted(grupos)))
    print(f"{len(postes)} postes em {len(grupos)} blocos.")


if __name__ == "__main__":
    main()
