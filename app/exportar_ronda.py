"""Grava os postes e os locais cobertos para a ronda no celular (docs/ronda).

Uso: python -m app.exportar_ronda
"""

import json
import math
import shutil
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

from . import chamados

GRAUS = 0.02  # lado do bloco; o mesmo valor está em docs/ronda/ronda.js
DESTINO = Path(__file__).resolve().parent.parent / "docs" / "ronda" / "postes"

VIADUTOS = "https://www.ide.df.gov.br/server/rest/services/Publico/pontes_viadutos_e_passarelas/MapServer/0/query"
COBERTOS = ("VIADUTO", "TUNEL", "PASSARELAS SUB")  # ponte e passarela elevada ficam a céu aberto


def cobertos(feicoes) -> list[list[int]]:
    """Contornos (lat, lon em 1e-5 grau, lista plana) dos locais onde o satélite pode não ver a luz."""
    return [
        [round(v * 1e5) for lon, lat, *_ in anel for v in (lat, lon)]
        for f in feicoes
        if f["attributes"]["oea_tipo"] in COBERTOS
        for anel in f.get("geometry", {}).get("rings", [])
    ]


def baixar_cobertos() -> list[list[int]]:
    pedido = urllib.parse.urlencode({"f": "json", "where": "1=1", "outFields": "oea_tipo", "outSR": 4326})
    with urllib.request.urlopen(VIADUTOS, pedido.encode(), timeout=60) as r:
        resposta = json.load(r)
    if not resposta.get("features") or resposta.get("exceededTransferLimit"):
        raise SystemExit("O Geoportal não devolveu a lista completa de viadutos.")
    return cobertos(resposta["features"])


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
    locais = baixar_cobertos()
    shutil.rmtree(DESTINO, ignore_errors=True)
    DESTINO.mkdir(parents=True)
    grupos = blocos(postes)
    for nome, lista in grupos.items():
        (DESTINO / f"{nome}.json").write_text(json.dumps(lista, separators=(",", ":")))
    (DESTINO / "indice.json").write_text(json.dumps(sorted(grupos)))
    (DESTINO / "cobertos.json").write_text(json.dumps(locais, separators=(",", ":")))
    print(f"{len(postes)} postes em {len(grupos)} blocos e {len(locais)} locais cobertos.")


if __name__ == "__main__":
    main()
