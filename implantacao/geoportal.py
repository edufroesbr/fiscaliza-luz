#!/usr/bin/env python3
"""Entra no Geoportal DF com o seu usuário, lista o que ele permite ver e baixa os postes.

Uso, no servidor: python3 geoportal.py [--camada "Pasta/Servico/MapServer/0"]
Pede usuário e senha na tela, ou lê de geoportal.env, na mesma pasta. A senha só é enviada ao próprio Geoportal,
por HTTPS, e nunca aparece na tela nem nos arquivos gerados. Só faz leitura.
"""

import argparse
import getpass
import gzip
import json
import os
import re
import stat
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SITE = "https://www.ide.df.gov.br"
SERVICOS = f"{SITE}/server/rest/services"
TOKEN = f"{SITE}/portal/sharing/rest/generateToken"
PASTA = Path(__file__).resolve().parent
INTERESSE = re.compile(r"poste|ilumin|lumin[aá]ria|noturn|noite|ortofoto|imagem|foto", re.I)
POSTE = re.compile(r"poste|ilumina", re.I)


class SemRedirecionar(urllib.request.HTTPRedirectHandler):
    """Não deixa a senha ou a chave de acesso seguirem para outro endereço."""

    def redirect_request(self, *_):
        return None


abridor = urllib.request.build_opener(SemRedirecionar)


def pedir(url: str, **campos) -> dict:
    corpo = urllib.parse.urlencode({**campos, "f": "json"}).encode()
    for tentativa in range(3):
        try:
            with abridor.open(urllib.request.Request(url, corpo), timeout=60) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            if tentativa == 2:
                return {"error": {"message": f"sem resposta ({type(e).__name__} {getattr(e, 'code', '')})"}}
            time.sleep(2)


def erro(r: dict) -> str:
    e = r.get("error")
    return "; ".join([str(e.get("message", "")), *map(str, e.get("details") or [])]) if e else ""


def liberar_simbolos():
    """Em alguns terminais, "@" ou "#" apagam a linha digitada. Desliga isso. Devolve como desfazer."""
    try:
        import termios
    except ImportError:
        return lambda: None
    entrada = sys.stdin.fileno()
    antes = termios.tcgetattr(entrada)
    novo = termios.tcgetattr(entrada)
    for tecla in ("VKILL", "VWERASE", "VLNEXT", "VREPRINT"):
        novo[6][getattr(termios, tecla)] = b"\0"
    if novo[6][termios.VERASE] not in (b"\x7f", b"\x08"):
        novo[6][termios.VERASE] = b"\x7f"
    termios.tcsetattr(entrada, termios.TCSANOW, novo)
    return lambda: termios.tcsetattr(entrada, termios.TCSANOW, antes)


def ler_acesso(arquivo: Path, mostrar: bool = False) -> tuple[str, str]:
    if not arquivo.exists():
        if not sys.stdin.isatty():
            sys.exit("Rode em um terminal, para digitar usuário e senha.")
        aparece = "aparece na tela e é limpa ao apertar Enter" if mostrar else "não aparece enquanto você digita"
        print(f"Login do Geoportal DF. A senha {aparece}. Ela não fica gravada.")
        desfazer = liberar_simbolos()
        try:
            usuario = input("Usuário: ").strip()
            senha = input("Senha: ") if mostrar else getpass.getpass("Senha: ")
        except (EOFError, KeyboardInterrupt):
            sys.exit("\nCancelado.")
        finally:
            desfazer()
            if mostrar:
                print("\033[H\033[2J\033[3J", end="", flush=True)
        print(f"Senha recebida com {len(senha)} caracteres. Entrando no Geoportal.")
        if not usuario or not senha:
            sys.exit("Usuário e senha são obrigatórios.")
        return usuario, senha
    if os.name == "posix" and arquivo.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        arquivo.chmod(0o600)
    dados = {}
    for linha in arquivo.read_text(encoding="utf-8-sig").splitlines():
        if "=" in linha and not linha.lstrip().startswith("#"):
            chave, valor = linha.split("=", 1)
            valor = valor.strip()
            if len(valor) > 1 and valor[0] == valor[-1] and valor[0] in "\"'":
                valor = valor[1:-1]
            dados[chave.strip()] = valor
    usuario, senha = dados.get("GEOPORTAL_USUARIO", ""), dados.get("GEOPORTAL_SENHA", "")
    if not usuario or not senha:
        sys.exit(f"Preencha GEOPORTAL_USUARIO e GEOPORTAL_SENHA em {arquivo}.")
    return usuario, senha


def entrar(usuario: str, senha: str) -> str:
    r = pedir(TOKEN, username=usuario, password=senha, client="referer", referer=SITE, expiration=60)
    if "token" not in r:
        sys.exit(f"O Geoportal não aceitou o login: {erro(r) or 'resposta inesperada'}.")
    return r["token"]


def camadas(chave: dict) -> tuple[list[dict], list[str]]:
    raiz = pedir(SERVICOS, **chave)
    if erro(raiz):
        sys.exit(f"Não consegui listar os serviços: {erro(raiz)}.")
    servicos, fechadas = list(raiz.get("services", [])), []
    for pasta in raiz.get("folders", []):
        r = pedir(f"{SERVICOS}/{urllib.parse.quote(pasta)}", **chave)
        if erro(r):
            fechadas.append(pasta)
        servicos += r.get("services", [])
    servicos = [s for s in servicos if s["type"] in ("MapServer", "FeatureServer", "ImageServer")]

    def ler(s):
        caminho = f"{s['name']}/{s['type']}"
        r = pedir(f"{SERVICOS}/{urllib.parse.quote(caminho)}", **chave)
        if s["type"] == "ImageServer" or not r.get("layers"):
            return [{"caminho": caminho, "nome": s["name"], "erro": erro(r)}]
        return [{"caminho": f"{caminho}/{c['id']}", "nome": c["name"], "erro": ""} for c in r["layers"]]

    with ThreadPoolExecutor(4) as grupo:
        return [c for lista in grupo.map(ler, servicos) for c in lista], fechadas


def baixar(caminho: str, chave: dict) -> Path | None:
    """Grava a camada inteira em GeoJSON compactado, com as coordenadas em graus."""
    url = f"{SERVICOS}/{urllib.parse.quote(caminho)}"
    info = pedir(url, **chave)
    ids = pedir(f"{url}/query", where="1=1", returnIdsOnly="true", **chave)
    if erro(info) or erro(ids):
        print(f"  {caminho}: {erro(info) or erro(ids)}")
        return None
    numeros, campo = sorted(ids.get("objectIds") or []), ids.get("objectIdFieldName")
    passo = min(info.get("maxRecordCount") or 1000, 1000)
    feicoes = []
    for i in range(0, len(numeros), passo):
        parte = numeros[i : i + passo]
        r = pedir(
            f"{url}/query",
            where=f"{campo} >= {parte[0]} AND {campo} <= {parte[-1]}",
            outFields="*",
            outSR=4326,
            returnGeometry="true",
            **chave,
        )
        if erro(r):
            print(f"  {caminho}: parou em {len(feicoes)} de {len(numeros)}: {erro(r)}")
            return None
        for f in r.get("features", []):
            g = f.get("geometry") or {}
            ponto = {"type": "Point", "coordinates": [g["x"], g["y"]]} if "x" in g else None
            feicoes.append({"type": "Feature", "properties": f["attributes"], "geometry": ponto})
        print(f"\r  {len(feicoes)} de {len(numeros)}", end="", flush=True)
    print()
    if len(feicoes) != len(numeros):
        print(f"  {caminho}: vieram {len(feicoes)} de {len(numeros)}. Arquivo não gravado.")
        return None
    destino = PASTA / f"geoportal-{re.sub(r'[^A-Za-z0-9]+', '-', caminho).strip('-')}.geojson.gz"
    with gzip.open(destino, "wt", encoding="utf-8") as saida:
        json.dump({"type": "FeatureCollection", "features": feicoes}, saida, ensure_ascii=False)
    return destino


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--camada", help="baixa só esta camada, ex.: Pasta/Servico/MapServer/0")
    p.add_argument("--sem-login", action="store_true", help="usa só o que é público")
    p.add_argument("--mostrar-senha", action="store_true", help="mostra a senha enquanto você digita")
    args = p.parse_args()
    chave = {}
    if not args.sem_login:
        chave = {"token": entrar(*ler_acesso(PASTA / "geoportal.env", args.mostrar_senha))}
        abridor.addheaders = [("Referer", SITE)]
        print("Login aceito.")
    if args.camada:
        alvos = [args.camada]
    else:
        lista, fechadas = camadas(chave)
        interesse = [c for c in lista if INTERESSE.search(c["nome"] + c["caminho"])]
        texto = "\n".join(f"{c['caminho']}  {c['nome']}  {c['erro']}".rstrip() for c in lista)
        (PASTA / "geoportal-camadas.txt").write_text(texto + "\n", encoding="utf-8")
        print(f"{len(lista)} camadas visíveis. Pastas sem acesso: {', '.join(fechadas) or 'nenhuma'}.")
        print("De interesse:", *(f"  {c['caminho']}  {c['nome']}" for c in interesse), sep="\n")
        alvos = [c["caminho"] for c in lista if POSTE.search(c["nome"]) and not c["erro"]]
        if not alvos:
            print("Nenhuma camada de postes visível para este usuário.")
    for caminho in alvos:
        print(f"Baixando {caminho}")
        arquivo = baixar(caminho, chave)
        if arquivo:
            print(f"  Gravado em {arquivo}")


if __name__ == "__main__":
    main()
