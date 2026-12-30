"""Confere o envio de ponta a ponta, com os dois contêineres ligados.
Uso: docker exec -i fiscaliza-luz python - < implantacao/conferir-envio.py
Cria um convite e um vídeo de teste e, no fim, apaga o envio e cancela o convite.
"""

import json
import time
import urllib.request
from datetime import datetime, timezone

import av
import numpy as np

BASE = "http://127.0.0.1:8000"


def pedir(caminho, metodo="GET", corpo=None, **cabecalhos):
    r = urllib.request.Request(BASE + caminho, corpo, cabecalhos, method=metodo)
    with urllib.request.urlopen(r, timeout=30) as resposta:
        return json.load(resposta)


with av.open("/tmp/teste.mp4", "w") as saida:
    faixa = saida.add_stream("libx264", rate=5)
    c = faixa.codec_context
    c.width, c.height, c.pix_fmt = 1280, 432, "yuv420p"
    for _ in range(100):
        saida.mux(faixa.encode(av.VideoFrame.from_ndarray(np.full((432, 1280, 3), 20, "u1"), format="rgb24")))
    saida.mux(faixa.encode())
with open("/tmp/teste.mp4", "rb") as f:
    video = f.read()

painel = {"X-Painel": "1", "Content-Type": "application/json"}
codigo = pedir("/api/convites", "POST", json.dumps({"nome": "teste", "dias": 1}).encode(), **painel)["codigo"]
convite = {"X-Convite": codigo}
trajeto = {
    "tipo": "mp4",
    "tamanho": len(video),
    "inicio": datetime.now(timezone.utc).isoformat(),
    "autorizo": True,
    "pontos": [{"t": s * 1000, "lat": -15.82 + s * 9e-5, "lon": -47.911, "precisao": 5} for s in range(21)],
}
envio = pedir("/ronda/envio", "POST", json.dumps(trajeto).encode(), **convite)["id"]
assert pedir(f"/ronda/envio/{envio}?posicao=0", "PUT", video, **convite)["completo"]
for _ in range(30):
    time.sleep(3)
    e = pedir("/ronda/envio", **convite)[0]
    if e["estado"] != "recebido":
        break
pedir(f"/ronda/envio/{envio}", "DELETE", **convite)
pedir(f"/api/convites/{next(c['id'] for c in pedir('/api/convites') if not c['cancelado'] and c['nome'] == 'teste')}", "DELETE", **painel)
assert e["estado"] == "analisado", e
print("Envio conferido:", e["postes"], "postes vistos")
