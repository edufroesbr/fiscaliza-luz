"""Abre os vídeos enviados por voluntários, em um contêiner sem rede e sem acesso ao banco.

O vídeo original nunca é exibido nem repassado. Daqui sai só uma versão reduzida, em tons de cinza,
em formato próprio, que não consegue carregar código: 4 bytes de instante + 320 x 108 pontos por quadro.
Uso: python -m app.verificador            (fica à espera de vídeos)
     python -m app.verificador um ARQUIVO SAIDA   (processo filho, com limites, para um vídeo)
"""

import json
import os
import re
import resource
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

PASTA = Path(os.environ.get("ENVIOS_PASTA", Path(__file__).resolve().parent.parent / ".dados" / "envios"))
ENTRADA, SAIDA = PASTA / "entrada", PASTA / "saida"
NOME = re.compile(r"^[0-9a-f]{32}\.(mp4|webm)$")

# Só o que a página Gravar trajeto produz.
LARGURA, ALTURA = 1280, 432
FORMATOS = {".mp4": "mp4", ".webm": "matroska"}
CODECS = {"h264", "hevc", "vp8", "vp9", "libvpx", "libvpx-vp9", "av1", "libdav1d"}
DURACAO_MAX = 16 * 60  # segundos
INTERVALO = 400  # milissegundos entre os quadros guardados
CLARO = 100  # mediana de brilho a partir da qual a cena não é noturna

PONTO = 4  # cada ponto da saída resume 4 x 4 da imagem
REGISTRO = np.dtype([("t", "<u4"), ("imagem", "u1", (ALTURA // PONTO, LARGURA // PONTO))])
QUADROS_MAX = DURACAO_MAX * 1000 // INTERVALO + 1
TEMPO_MAX = 900  # segundos de processamento por vídeo

MOTIVOS = {
    10: "formato não aceito",
    11: "não foi gravado pela página Gravar trajeto",
    12: "vídeo longo demais",
    13: "vídeo gravado de dia ou em lugar claro",
    14: "vídeo sem imagens suficientes",
}
FALHA = "não foi possível abrir o vídeo"


def reduzir(imagem):
    """Média de 2 x 2 e depois o maior de 2 x 2: mantém a luz pequena e ignora um ponto isolado."""
    a = imagem.reshape(ALTURA // 2, 2, LARGURA // 2, 2).mean((1, 3))
    return a.reshape(ALTURA // PONTO, 2, LARGURA // PONTO, 2).max((1, 3)).astype("u1")


def converter(origem: Path, destino: Path) -> int:
    """Devolve 0 ou o código de MOTIVOS."""
    import av

    opcoes = {"codec_whitelist": ",".join(sorted(CODECS)), "format_whitelist": "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm"}
    with open(origem, "rb") as arquivo:
        try:
            video = av.open(arquivo, format=FORMATOS[origem.suffix], options=opcoes)
        except (av.error.FFmpegError, ValueError):
            return 10
        with video:
            if len(video.streams) != 1 or len(video.streams.video) != 1:
                return 11
            faixa = video.streams.video[0]
            if faixa.codec_context.name not in CODECS:
                return 10
            if (faixa.codec_context.width, faixa.codec_context.height) != (LARGURA, ALTURA):
                return 11
            faixa.codec_context.thread_count = 1
            proximo, n, brilhos = 0, 0, []
            with open(destino, "wb") as saida:
                for quadro in video.decode(faixa):
                    if (quadro.width, quadro.height) != (LARGURA, ALTURA):
                        return 11
                    t = (quadro.time or 0) * 1000
                    if t > DURACAO_MAX * 1000 or n >= QUADROS_MAX:
                        return 12
                    if t < proximo:
                        continue
                    proximo = t + INTERVALO
                    imagem = quadro.to_ndarray(format="gray")
                    brilhos.append(float(np.median(imagem)))
                    registro = np.zeros(1, REGISTRO)
                    registro["t"], registro["imagem"] = int(t), reduzir(imagem)
                    saida.write(registro.tobytes())
                    n += 1
    if n < 10:
        return 14
    return 13 if np.median(brilhos) > CLARO else 0


def _limites():
    resource.setrlimit(resource.RLIMIT_CPU, (TEMPO_MAX, TEMPO_MAX))
    resource.setrlimit(resource.RLIMIT_FSIZE, (QUADROS_MAX * REGISTRO.itemsize,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def verificar(origem: Path):
    """Converte em um processo filho. Se ele travar ou quebrar, o vídeo é recusado e a fila segue."""
    parcial, final = SAIDA / f"{origem.stem}.parcial", SAIDA / f"{origem.stem}.quadros"
    try:
        codigo = subprocess.run(
            [sys.executable, "-m", "app.verificador", "um", str(origem), str(parcial)],
            timeout=TEMPO_MAX + 60,
            preexec_fn=_limites,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ).returncode
    except subprocess.TimeoutExpired:
        codigo = -1
    if codigo == 0:
        parcial.replace(final)
        resultado = {"ok": True}
    else:
        parcial.unlink(missing_ok=True)
        resultado = {"ok": False, "motivo": codigo if codigo in MOTIVOS else 0}
    aviso = SAIDA / f"{origem.stem}.tmp"
    aviso.write_text(json.dumps(resultado))
    aviso.replace(SAIDA / f"{origem.stem}.json")


def pendentes():
    return sorted(
        (a for a in ENTRADA.glob("*.*") if NOME.match(a.name) and not (SAIDA / f"{a.stem}.json").exists()),
        key=lambda a: a.stat().st_mtime,
    )


def main():
    if sys.argv[1:2] == ["um"]:
        sys.exit(converter(Path(sys.argv[2]), Path(sys.argv[3])))
    while True:
        for origem in pendentes():
            verificar(origem)
        time.sleep(10)


if __name__ == "__main__":
    main()
