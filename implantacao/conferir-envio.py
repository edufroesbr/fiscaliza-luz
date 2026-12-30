"""Confere o envio de ponta a ponta, com os dois contêineres ligados.
Uso: docker exec -i fiscaliza-luz python - < implantacao/conferir-envio.py
Cria um convite e um vídeo de teste e, no fim, apaga o envio e cancela o convite.
"""

import json
import time
import urllib.error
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
    c.thread_count = 1  # mesmo resultado em qualquer servidor
    ruido = np.random.default_rng(1)  # imagem lisa gera um arquivo menor que o mínimo aceito
    for _ in range(100):
        imagem = ruido.integers(0, 40, (432, 1280, 3), "u1")
        saida.mux(faixa.encode(av.VideoFrame.from_ndarray(imagem, format="rgb24")))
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
try:
    envio = pedir("/ronda/envio", "POST", json.dumps(trajeto).encode(), **convite)["id"]
    posicao = 0
    while posicao < len(video):
        parte = video[posicao : posicao + 1_000_000]
        posicao = pedir(f"/ronda/envio/{envio}?posicao={posicao}", "PUT", parte, **convite)["recebido"]
    for _ in range(60):
        time.sleep(3)
        e = pedir("/ronda/envio", **convite)[0]
        if e["estado"] != "recebido":
            break
    pedir(f"/ronda/envio/{envio}", "DELETE", **convite)
except urllib.error.HTTPError as erro:
    raise SystemExit(f"Falhou: {erro.code} {erro.read().decode()}") from None
finally:
    for c in pedir("/api/convites"):
        if c["nome"] == "teste" and not c["cancelado"]:
            pedir(f"/api/convites/{c['id']}", "DELETE", **painel)
if e["estado"] != "analisado":
    raise SystemExit(f"Falhou: {e['estado']} {e['motivo'] or ''}")
print("Envio conferido:", e["postes"], "postes vistos")
