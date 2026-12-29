#!/usr/bin/env python3
"""Entra no Geoportal DF com a sua conta (CPF e senha), lista as camadas liberadas e baixa os postes.

Uso, no servidor: python3 geoportal.py [--mostrar-senha] [--camada TEXTO]
Pede CPF e senha na tela, ou lê de geoportal.env, na mesma pasta. O login é o mesmo da página
www.ide.df.gov.br/geoportal, e só são abertas as camadas que ela libera para a conta. A senha só é
enviada ao serviço de login do Geoportal, por HTTPS, e nunca aparece nos arquivos gerados. Só faz leitura.
"""

import argparse
import base64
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
from pathlib import Path

LOGIN = "https://api.seduh.df.gov.br/autenticacao-geo/v1/auth/login"
DOMINIO = ".df.gov.br"  # a chave de acesso nunca sai deste domínio
SITE = "https://www.ide.df.gov.br"
PASTA = Path(__file__).resolve().parent
POSTE = re.compile(r"\bpostes?\b|ilumina", re.I)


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
            usuario = input("CPF: ").strip()
            senha = input("Senha: ") if mostrar else getpass.getpass("Senha: ")
        except (EOFError, KeyboardInterrupt):
            sys.exit("\nCancelado.")
        finally:
            desfazer()
            if mostrar:
                print("\033[H\033[2J\033[3J", end="", flush=True)
        print(f"Senha recebida com {len(senha)} caracteres. Entrando no Geoportal.")
        if not usuario or not senha:
            sys.exit("CPF e senha são obrigatórios.")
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


def entrar(cpf: str, senha: str) -> tuple[str, list[dict]]:
    """Devolve a chave das camadas privadas e as camadas liberadas para a conta."""
    corpo = json.dumps({"nrCpf": re.sub(r"\D", "", cpf), "password": senha}).encode()
    cabecalho = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "fiscaliza-luz"}
    try:
        with abridor.open(urllib.request.Request(LOGIN, corpo, cabecalho), timeout=60) as r:
            dados = json.load(r)
    except urllib.error.HTTPError as e:
        try:
            motivo = json.load(e).get("message")
        except (ValueError, AttributeError):
            motivo = None
        motivo = ", ".join(motivo) if isinstance(motivo, list) else motivo
        sys.exit(f"O Geoportal não aceitou o login (código {e.code}): {(motivo or 'sem explicação').rstrip('.')}.")
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        sys.exit(f"O serviço de login não respondeu ({type(e).__name__}). Tente de novo mais tarde.")
    interno = dados.get("data") if isinstance(dados.get("data"), dict) else {}
    partes = [dados, interno, dados.get("user") or {}, interno.get("user") or {}]
    acesso = next((p[c] for p in partes for c in ("accessToken", "access_token", "token") if p.get(c)), "")
    chave = next((p[c] for p in partes for c in ("privateLayerToken", "private_layer_token") if p.get(c)), "")
    chave = chave or conteudo_do_token(acesso).get("privateLayerToken", "")
    lista = next((p["layers"] for p in partes if isinstance(p.get("layers"), list)), None)
    if lista is None:
        sys.exit(f"Login aceito, mas a resposta mudou de formato. Campos recebidos: {', '.join(sorted(dados))}.")
    return chave, [c for c in lista if isinstance(c, dict) and c.get("url")]


def conteudo_do_token(token: str) -> dict:
    try:
        meio = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(meio + "=" * (-len(meio) % 4)))
    except (IndexError, ValueError):
        return {}


def nome(camada: dict) -> str:
    return str(camada.get("title") or camada.get("name") or camada["url"].rstrip("/").split("/")[-2])


def confiavel(url: str) -> bool:
    u = urllib.parse.urlsplit(url)
    return u.scheme == "https" and (u.hostname or "").endswith(DOMINIO)


def subcamadas(camada: dict, chave: dict) -> list[tuple[str, str]]:
    """Endereço e nome de cada camada de um serviço; um serviço pode ter várias."""
    url = camada["url"].split("?")[0].rstrip("/")
    if not re.search(r"/(MapServer|FeatureServer)$", url):
        return [(url, nome(camada))]
    r = pedir(url, **chave)
    if erro(r):
        print(f"  {nome(camada)}: {erro(r)}")
    return [(f"{url}/{c['id']}", f"{nome(camada)}: {c['name']}") for c in r.get("layers", []) if not c.get("subLayerIds")]


def baixar(url: str, titulo: str, chave: dict) -> Path | None:
    """Grava a camada inteira em GeoJSON compactado, com as coordenadas em graus."""
    info = pedir(url, **chave)
    ids = pedir(f"{url}/query", where="1=1", returnIdsOnly="true", **chave)
    if erro(info) or erro(ids):
        print(f"  {titulo}: {erro(info) or erro(ids)}")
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
            print(f"  {titulo}: parou em {len(feicoes)} de {len(numeros)}: {erro(r)}")
            return None
        for f in r.get("features", []):
            g = f.get("geometry") or {}
            ponto = {"type": "Point", "coordinates": [g["x"], g["y"]]} if "x" in g else None
            feicoes.append({"type": "Feature", "properties": f["attributes"], "geometry": ponto})
        print(f"\r  {len(feicoes)} de {len(numeros)}", end="", flush=True)
    print()
    if len(feicoes) != len(numeros):
        print(f"  {titulo}: vieram {len(feicoes)} de {len(numeros)}. Arquivo não gravado.")
        return None
    destino = PASTA / f"geoportal-{re.sub(r'[^A-Za-z0-9]+', '-', url.split('/rest/services/')[-1]).strip('-')}.geojson.gz"
    with gzip.open(destino, "wt", encoding="utf-8") as saida:
        json.dump({"type": "FeatureCollection", "features": feicoes}, saida, ensure_ascii=False)
    return destino


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--camada", help="baixa as camadas liberadas cujo nome contém este texto (padrão: postes)")
    p.add_argument("--mostrar-senha", action="store_true", help="mostra a senha enquanto você digita")
    args = p.parse_args()
    token, lista = entrar(*ler_acesso(PASTA / "geoportal.env", args.mostrar_senha))
    abridor.addheaders = [("Referer", SITE), ("User-Agent", "fiscaliza-luz")]
    texto = "\n".join(f"{'privada' if c.get('private') else 'pública'}  {nome(c)}  {c['url']}" for c in lista)
    (PASTA / "geoportal-camadas.txt").write_text(texto + "\n", encoding="utf-8")
    print(f"Login aceito. Camadas liberadas para a sua conta: {len(lista)}.")
    for c in lista[:40]:
        print(f"  {nome(c)}")
    if len(lista) > 40:
        print(f"  ... e mais {len(lista) - 40}, em {PASTA / 'geoportal-camadas.txt'}")
    procura = re.compile(re.escape(args.camada), re.I) if args.camada else POSTE
    achou = False
    for c in lista:
        if not confiavel(c["url"]):
            continue
        chave = {"token": token} if c.get("private") and token else {}
        inteira = procura.search(nome(c)) or procura.search(c["url"])
        for url, titulo in subcamadas(c, chave):
            if not inteira and not procura.search(titulo):
                continue
            achou = True
            print(f"Baixando {titulo}")
            arquivo = baixar(url, titulo, chave)
            if arquivo:
                print(f"  Gravado em {arquivo}")
    if not achou:
        print("Nenhuma camada de postes entre as liberadas para esta conta.")


if __name__ == "__main__":
    main()
