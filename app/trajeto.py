"""Compara um trajeto gravado à noite (docs/ronda/trajeto.html) com a posição dos postes.

Protótipo: o resultado é indício para conferir no local e não abre chamado.
Uso: python -m app.trajeto trajeto.mp4 trajeto.json postes.csv   (CSV com codigo,lat,lon)
Exige: pip install opencv-python-headless
"""

import csv
import json
import sys

import numpy as np

PERTO, LONGE = 12, 45  # metros à frente em que a luminária aparece bem
ABERTURA = 65  # abertura horizontal da câmera, em graus; varia com o celular
FOLGA = 0.08  # erro aceito na posição horizontal, em fração da largura
BRILHO = 200  # de 0 a 255
QUADROS = 4  # mínimo de quadros úteis para dar opinião
PRECISAO = 15  # descarta posição com erro maior, em metros


def _metros(lat, lon, lat0, lon0):
    return (
        (np.asarray(lon) - lon0) * 111320 * np.cos(np.radians(lat0)),
        (np.asarray(lat) - lat0) * 110574,
    )


def caminho(pontos):
    """Posição e rumo por instante; o rumo vem do deslocamento, que é mais estável que o do aparelho."""
    p = [q for q in pontos if q["precisao"] <= PRECISAO]
    saida = []
    for a, b in zip(p, p[1:]):
        x, y = _metros(b["lat"], b["lon"], a["lat"], a["lon"])
        if np.hypot(x, y) >= 3 and b["t"] - a["t"] <= 5000:
            saida.append((a, b, float(np.degrees(np.arctan2(x, y)))))
    return saida


def no_instante(trechos, t):
    for a, b, rumo in trechos:
        if a["t"] <= t <= b["t"]:
            f = (t - a["t"]) / (b["t"] - a["t"])
            return a["lat"] + f * (b["lat"] - a["lat"]), a["lon"] + f * (b["lon"] - a["lon"]), rumo
    return None


def colunas(lat, lon, rumo, postes, abertura=ABERTURA):
    """Coluna da imagem (0 a 1) em que cada poste deveria aparecer; NaN se está fora de alcance."""
    x, y = _metros(postes[:, 0], postes[:, 1], lat, lon)
    angulo = (np.degrees(np.arctan2(x, y)) - rumo + 180) % 360 - 180
    dist = np.hypot(x, y)
    col = 0.5 + np.tan(np.radians(np.clip(angulo, -80, 80))) / (2 * np.tan(np.radians(abertura / 2)))
    fora = (dist < PERTO) | (dist > LONGE) | (abs(angulo) > 80) | (col < FOLGA) | (col > 1 - FOLGA)
    return np.where(fora, np.nan, col)


def avaliar(quadros, pontos, postes, abertura=ABERTURA, linhas=2):
    """quadros: pares (milissegundos, imagem em tons de cinza). Devolve (vistos, acesos) por poste.

    linhas: quantos pontos claros na mesma coluna contam como luz; 1 na imagem já reduzida.
    """
    trechos = caminho(pontos)
    vistos, acesos = np.zeros(len(postes), int), np.zeros(len(postes), int)
    for t, imagem in quadros:
        onde = no_instante(trechos, t)
        if onde is None:
            continue
        largura = imagem.shape[1]
        claro = (imagem >= BRILHO).sum(0) >= linhas
        for i, col in enumerate(colunas(*onde, postes, abertura)):
            if np.isfinite(col):
                a, b = int((col - FOLGA) * largura), int((col + FOLGA) * largura) + 1
                vistos[i] += 1
                acesos[i] += claro[a:b].any()
    return vistos, acesos


def situacao(vistos, acesos):
    """Na dúvida, não acusa: qualquer luz na direção do poste em mais de 1 a cada 5 quadros impede a suspeita."""
    if vistos < QUADROS:
        return "sem visão"
    parte = acesos / vistos
    return "suspeito" if parte <= 0.2 else "aceso" if parte >= 0.6 else "em dúvida"


def quadros_do_video(arquivo, intervalo=400):
    import cv2

    video = cv2.VideoCapture(arquivo)
    proximo = 0
    while True:
        ok, imagem = video.read()
        if not ok:
            break
        t = video.get(cv2.CAP_PROP_POS_MSEC)
        if t >= proximo:
            proximo = t + intervalo
            yield t, cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY)
    video.release()


def main():
    video, posicoes, cadastro = sys.argv[1:4]
    with open(posicoes) as f:
        pontos = json.load(f)["pontos"]
    with open(cadastro, newline="") as f:
        linhas = list(csv.DictReader(f))
    postes = np.array([[float(q["lat"]), float(q["lon"])] for q in linhas])
    vistos, acesos = avaliar(quadros_do_video(video), pontos, postes)
    print("codigo,situacao,quadros,quadros_com_luz")
    for q, v, a in zip(linhas, vistos, acesos):
        if v:
            print(f"{q['codigo']},{situacao(v, a)},{v},{a}")


if __name__ == "__main__":
    main()
