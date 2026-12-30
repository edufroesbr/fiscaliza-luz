"""Recebe trajetos gravados por voluntários convidados.

Regras: só entra quem tem convite; só entra o que a página Gravar trajeto produz; o vídeo é aberto em
outro contêiner, sem rede (app/verificador.py); vídeo e trajeto são apagados logo depois da análise.
Fica só o resultado por poste, que é indício para conferir no local e não abre chamado.
"""

import asyncio
import hashlib
import json
import secrets
import shutil
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Literal

import numpy as np
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import AwareDatetime, BaseModel, Field, ValidationError
from scipy.spatial import cKDTree

from . import chamados, trajeto
from . import verificador as v

VIDEO_MAX = 300_000_000  # bytes
PARTE_MAX = 2_000_000
TRAJETO_MAX = 1_000_000
GUARDADO_MAX = 3_000_000_000  # soma dos vídeos à espera de análise
LIVRE_MIN = 3_000_000_000  # espaço que sempre sobra no disco
POR_DIA = 10  # envios por convite em 24 horas
SIMULTANEOS = 4
ASSINATURAS = {"mp4": (4, b"ftyp"), "webm": (0, b"\x1a\x45\xdf\xa3")}
FUSO = timezone(timedelta(hours=-3))

ESQUEMA = """
CREATE TABLE IF NOT EXISTS convites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resumo TEXT NOT NULL UNIQUE,
    nome TEXT NOT NULL,
    criado TEXT NOT NULL,
    validade TEXT NOT NULL,
    cancelado INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS envios (
    id TEXT PRIMARY KEY,
    convite INTEGER NOT NULL,
    criado TEXT NOT NULL,
    noite TEXT NOT NULL,
    tipo TEXT NOT NULL,
    tamanho INTEGER NOT NULL,
    recebido INTEGER NOT NULL DEFAULT 0,
    estado TEXT NOT NULL,
    motivo TEXT,
    pontos TEXT
);
CREATE TABLE IF NOT EXISTS leituras (
    envio TEXT NOT NULL,
    poste TEXT NOT NULL,
    noite TEXT NOT NULL,
    situacao TEXT NOT NULL,
    PRIMARY KEY (envio, poste)
);
"""

publico = APIRouter(prefix="/ronda/envio")
painel = APIRouter(prefix="/api")
trava = threading.Lock()
em_curso = 0


@contextmanager
def conectar():
    with chamados.conectar() as con:
        con.executescript(ESQUEMA)
        yield con


def _agora():
    return datetime.now(timezone.utc)


def _iso(d):
    return d.astimezone(timezone.utc).isoformat(timespec="seconds")


# --- Entrada pública, com convite ---


class Ponto(BaseModel):
    t: int = Field(ge=0, le=v.DURACAO_MAX * 1000)
    lat: float = Field(ge=-16.1, le=-15.4)  # Distrito Federal
    lon: float = Field(ge=-48.4, le=-47.2)
    precisao: int = Field(ge=0, le=100_000)


class Inicio(BaseModel):
    tipo: Literal["mp4", "webm"]
    tamanho: int = Field(ge=10_000, le=VIDEO_MAX)
    inicio: AwareDatetime
    autorizo: Literal[True]
    pontos: list[Ponto] = Field(min_length=10, max_length=5000)


def _convite(codigo):
    if codigo and len(codigo) <= 100:
        resumo = hashlib.sha256(codigo.encode()).hexdigest()
        with conectar() as con:
            c = con.execute(
                "SELECT id FROM convites WHERE resumo = ? AND NOT cancelado AND validade > ?", (resumo, _iso(_agora()))
            ).fetchone()
        if c:
            return c["id"]
    raise HTTPException(401, "Convite inválido ou vencido. Peça um novo link a quem convidou você.")


async def _corpo(request, limite):
    """Lê o corpo aos poucos e para no limite, sem confiar no tamanho declarado."""
    global em_curso
    if em_curso >= SIMULTANEOS:
        raise HTTPException(503, "Muitos envios agora. Tente em um minuto.")
    em_curso += 1
    try:
        dados = bytearray()
        async with asyncio.timeout(90):
            async for pedaco in request.stream():
                dados += pedaco
                if len(dados) > limite:
                    raise HTTPException(413, "Envio maior que o permitido.")
        return bytes(dados)
    except TimeoutError:
        raise HTTPException(408, "A conexão está lenta demais. Tente em uma rede melhor.") from None
    finally:
        em_curso -= 1


def _conferir_trajeto(p: Inicio):
    if not _agora() - timedelta(days=7) <= p.inicio <= _agora() + timedelta(hours=1):
        raise HTTPException(422, "A gravação precisa ser dos últimos 7 dias.")
    bons = [q for q in p.pontos if q.precisao <= trajeto.PRECISAO]
    if len(bons) < 10:
        raise HTTPException(422, "A posição ficou imprecisa demais para usar este trajeto.")
    t = np.array([q.t for q in bons])
    x, y = trajeto._metros([q.lat for q in bons], [q.lon for q in bons], bons[0].lat, bons[0].lon)
    passo, tempo = np.hypot(np.diff(x), np.diff(y)), np.diff(t) / 1000
    if (tempo < 0).any() or (passo > 60 * np.maximum(tempo, 1) + 30).any():
        raise HTTPException(422, "O trajeto tem saltos impossíveis.")
    if np.hypot(x, y).max() < 100:
        raise HTTPException(422, "O trajeto precisa ter pelo menos 100 metros.")


def _apagar_arquivos(envio):
    for pasta, fins in ((v.ENTRADA, ("parte", "mp4", "webm")), (v.SAIDA, ("json", "quadros", "parcial", "tmp"))):
        for fim in fins:
            (pasta / f"{envio}.{fim}").unlink(missing_ok=True)


def _iniciar(convite, p: Inicio):
    _conferir_trajeto(p)
    v.ENTRADA.mkdir(parents=True, exist_ok=True)
    with trava, conectar() as con:
        ontem = _iso(_agora() - timedelta(days=1))
        # Um envio por vez: começar outro descarta o que ficou pela metade.
        for r in con.execute("SELECT id FROM envios WHERE convite = ? AND estado = 'recebendo'", (convite,)).fetchall():
            _apagar_arquivos(r["id"])
            con.execute("UPDATE envios SET estado = 'recusado', motivo = 'interrompido', pontos = NULL WHERE id = ?", (r["id"],))
        con.commit()
        if con.execute("SELECT count(*) FROM envios WHERE convite = ? AND criado > ?", (convite, ontem)).fetchone()[0] >= POR_DIA:
            raise HTTPException(429, f"Limite de {POR_DIA} envios em 24 horas. Tente amanhã.")
        guardado = con.execute(
            "SELECT coalesce(sum(tamanho), 0) FROM envios WHERE estado IN ('recebendo', 'recebido')"
        ).fetchone()[0]
        if guardado + p.tamanho > GUARDADO_MAX or shutil.disk_usage(v.ENTRADA).free - p.tamanho < LIVRE_MIN:
            raise HTTPException(507, "O servidor está cheio agora. Guarde o arquivo e tente mais tarde.")
        envio = secrets.token_hex(16)
        noite = (p.inicio.astimezone(FUSO) - timedelta(hours=12)).date().isoformat()
        con.execute(
            "INSERT INTO envios (id, convite, criado, noite, tipo, tamanho, estado, pontos) VALUES (?,?,?,?,?,?,'recebendo',?)",
            (envio, convite, _iso(_agora()), noite, p.tipo, p.tamanho, json.dumps([q.model_dump() for q in p.pontos])),
        )
    return {"id": envio, "recebido": 0, "parte": PARTE_MAX}


def _guardar(convite, envio, posicao, dados):
    with trava, conectar() as con:
        e = con.execute("SELECT * FROM envios WHERE id = ? AND convite = ?", (envio, convite)).fetchone()
        if e is None:
            raise HTTPException(404, "Envio não encontrado.")
        if e["estado"] != "recebendo" or posicao != e["recebido"]:
            return {"recebido": e["recebido"], "completo": e["recebido"] == e["tamanho"]}
        total = posicao + len(dados)
        inicio, marca = ASSINATURAS[e["tipo"]]
        if not dados or total > e["tamanho"] or (posicao == 0 and dados[inicio : inicio + 4] != marca):
            _apagar_arquivos(envio)
            con.execute("UPDATE envios SET estado = 'recusado', motivo = ?, pontos = NULL WHERE id = ?", (v.MOTIVOS[10], envio))
            con.commit()
            raise HTTPException(415, "Arquivo não aceito. Envie só gravações feitas nesta página.")
        parte = v.ENTRADA / f"{envio}.parte"
        with open(parte, "r+b" if posicao else "wb") as f:
            f.seek(posicao)
            f.write(dados)
            f.truncate()
        completo = total == e["tamanho"]
        if completo:
            parte.replace(v.ENTRADA / f"{envio}.{e['tipo']}")
        con.execute("UPDATE envios SET recebido = ?, estado = ? WHERE id = ?", (total, "recebido" if completo else "recebendo", envio))
        return {"recebido": total, "completo": completo}


@publico.post("")
async def iniciar(request: Request, x_convite: str = Header(default="")):
    convite = await run_in_threadpool(_convite, x_convite)
    corpo = await _corpo(request, TRAJETO_MAX)
    try:
        pedido = Inicio.model_validate_json(corpo)
    except ValidationError:
        raise HTTPException(422, "Trajeto não aceito. Grave no Distrito Federal, por esta página, por até 15 minutos.") from None
    return await run_in_threadpool(_iniciar, convite, pedido)


@publico.put("/{envio}")
async def receber(envio: str, posicao: int, request: Request, x_convite: str = Header(default="")):
    convite = await run_in_threadpool(_convite, x_convite)
    dados = await _corpo(request, PARTE_MAX)
    return await run_in_threadpool(_guardar, convite, envio, posicao, dados)


@publico.get("")
def meus_envios(x_convite: str = Header(default="")):
    return _listar("WHERE e.convite = ?", (_convite(x_convite),))


@publico.delete("/{envio}")
def apagar(envio: str, x_convite: str = Header(default="")):
    """O voluntário pode retirar o que enviou, com os resultados."""
    convite = _convite(x_convite)
    with trava, conectar() as con:
        if con.execute("DELETE FROM envios WHERE id = ? AND convite = ?", (envio, convite)).rowcount == 0:
            raise HTTPException(404, "Envio não encontrado.")
        con.execute("DELETE FROM leituras WHERE envio = ?", (envio,))
        _apagar_arquivos(envio)
    return {"apagado": True}


# --- Análise ---


def _postes_perto(pontos):
    bons = [q for q in pontos if q["precisao"] <= trajeto.PRECISAO]
    lat, lon = np.array([q["lat"] for q in bons]), np.array([q["lon"] for q in bons])
    with chamados.conectar() as con:
        linhas = con.execute(
            "SELECT codigo, lat, lon FROM postes WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?",
            (lat.min() - 0.001, lat.max() + 0.001, lon.min() - 0.001, lon.max() + 0.001),
        ).fetchall()
    if not linhas:
        return [], np.empty((0, 2))
    p = np.array([[r["lat"], r["lon"]] for r in linhas])
    caminho = np.c_[trajeto._metros(lat, lon, lat[0], lon[0])]
    perto = cKDTree(caminho).query(np.c_[trajeto._metros(p[:, 0], p[:, 1], lat[0], lon[0])])[0] <= 90
    return [r["codigo"] for r, k in zip(linhas, perto) if k], p[perto]


def _analisar(envio, pontos):
    """Lê a saída do verificador sem confiar nela: tamanho exato e só números."""
    arquivo = v.SAIDA / f"{envio}.quadros"
    tamanho = arquivo.stat().st_size
    if tamanho == 0 or tamanho % v.REGISTRO.itemsize or tamanho > v.QUADROS_MAX * v.REGISTRO.itemsize:
        raise ValueError(v.FALHA)
    quadros = np.memmap(arquivo, v.REGISTRO, "r")
    if abs(int(quadros["t"].max()) - max(q["t"] for q in pontos)) > 15_000:
        raise ValueError("o vídeo e o trajeto têm durações diferentes")
    codigos, postes = _postes_perto(pontos)
    vistos, acesos = trajeto.avaliar(((int(q["t"]), q["imagem"]) for q in quadros), pontos, postes, linhas=1)
    return [(c, trajeto.situacao(a, b)) for c, a, b in zip(codigos, vistos, acesos) if a]


def processar():
    with conectar() as con:
        fila = con.execute("SELECT * FROM envios WHERE estado = 'recebido'").fetchall()
    velho = _iso(_agora() - timedelta(days=1))
    for e in fila:
        aviso, motivo, leituras = v.SAIDA / f"{e['id']}.json", None, []
        try:
            if aviso.exists():
                with open(aviso) as f:
                    r = json.loads(f.read(1000))
                if r["ok"] is not True:
                    raise ValueError(v.MOTIVOS.get(r["motivo"], v.FALHA))
                leituras = _analisar(e["id"], json.loads(e["pontos"]))
            elif e["criado"] < velho:
                raise ValueError(v.FALHA)
            else:
                continue
        except ValueError as erro:
            motivo = v.FALHA if isinstance(erro, json.JSONDecodeError) else str(erro)
        except (OSError, KeyError, TypeError):
            motivo = v.FALHA
        with trava, conectar() as con:
            # Se o voluntário apagou o envio durante a análise, nada é gravado.
            if con.execute(
                "UPDATE envios SET estado = ?, motivo = ?, pontos = NULL WHERE id = ?",
                ("recusado" if motivo else "analisado", motivo, e["id"]),
            ).rowcount:
                con.executemany(
                    "INSERT OR REPLACE INTO leituras VALUES (?,?,?,?)", [(e["id"], c, e["noite"], s) for c, s in leituras]
                )
            _apagar_arquivos(e["id"])
    with trava, conectar() as con:
        for r in con.execute("SELECT id FROM envios WHERE estado = 'recebendo' AND criado < ?", (velho,)).fetchall():
            _apagar_arquivos(r["id"])
            con.execute("UPDATE envios SET estado = 'recusado', motivo = 'interrompido', pontos = NULL WHERE id = ?", (r["id"],))


def rotina():
    while True:
        try:
            processar()
        except Exception as e:  # noqa: BLE001 - a rotina não pode parar por causa de um envio
            print(f"envios: {type(e).__name__}", flush=True)
        time.sleep(20)


# --- Painel, protegido por senha no Caddy ---


class NovoConvite(BaseModel):
    nome: str = Field(min_length=1, max_length=60)
    dias: int = Field(default=30, ge=1, le=90)


def _painel(x_painel):
    # Outra página não consegue mandar este cabeçalho em nome de quem está com o painel aberto.
    if x_painel != "1":
        raise HTTPException(403, "Pedido recusado.")


def _listar(filtro="", valores=()):
    with conectar() as con:
        return [
            dict(r)
            for r in con.execute(
                "SELECT e.id, e.criado, e.noite, e.estado, e.motivo, c.nome AS convite, count(l.poste) AS postes, "
                "coalesce(sum(l.situacao = 'suspeito'), 0) AS suspeitos FROM envios e JOIN convites c ON c.id = e.convite "
                f"LEFT JOIN leituras l ON l.envio = e.id {filtro} GROUP BY e.id ORDER BY e.criado DESC LIMIT 200",
                valores,
            )
        ]


@painel.get("/envios")
def listar_envios():
    return _listar()


@painel.get("/convites")
def listar_convites():
    with conectar() as con:
        return [dict(r) for r in con.execute("SELECT id, nome, criado, validade, cancelado FROM convites ORDER BY id DESC")]


@painel.post("/convites")
def criar_convite(p: NovoConvite, x_painel: str = Header(default="")):
    _painel(x_painel)
    codigo = secrets.token_urlsafe(18)
    with conectar() as con:
        con.execute(
            "INSERT INTO convites (resumo, nome, criado, validade) VALUES (?,?,?,?)",
            (hashlib.sha256(codigo.encode()).hexdigest(), p.nome, _iso(_agora()), _iso(_agora() + timedelta(days=p.dias))),
        )
    return {"codigo": codigo}


@painel.delete("/convites/{convite}")
def cancelar_convite(convite: int, x_painel: str = Header(default="")):
    _painel(x_painel)
    with conectar() as con:
        con.execute("UPDATE convites SET cancelado = 1 WHERE id = ?", (convite,))
    return {"cancelado": True}


@painel.get("/passagens")
def passagens():
    """Postes vistos apagados em duas noites diferentes ou mais, sem nenhuma passagem acesa depois da primeira."""
    with conectar() as con:
        linhas = con.execute(
            "WITH s AS (SELECT poste, count(DISTINCT noite) AS noites, min(noite) AS desde, max(noite) AS ultima "
            "FROM leituras WHERE situacao = 'suspeito' GROUP BY poste) "
            "SELECT p.codigo, p.lat, p.lon, s.noites, s.desde, s.ultima FROM s JOIN postes p ON p.codigo = s.poste "
            "WHERE s.noites >= 2 AND NOT EXISTS (SELECT 1 FROM leituras a WHERE a.poste = s.poste "
            "AND a.situacao = 'aceso' AND a.noite >= s.desde) ORDER BY s.noites DESC, s.ultima DESC LIMIT 500"
        ).fetchall()
    return [dict(r) for r in linhas]
