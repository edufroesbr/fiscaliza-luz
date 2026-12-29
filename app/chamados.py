"""Cadastro de postes e chamados de manutenção, em SQLite."""

import csv
import io
import json
import math
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .fontes import NORTE, OESTE, RES

BANCO = Path(os.environ.get("ILUMINACAO_DB", Path(__file__).resolve().parent.parent / ".dados" / "iluminacao.db"))

STATUS = ("a confirmar", "aberto", "enviado", "em inspeção", "resolvido", "improcedente")
MAX_POR_VERIFICACAO = 30
ENCERRADOS = ("resolvido", "improcedente")
MOTIVOS = {
    "satelite": "Queda de brilho detectada por satélite",
    "apagada": "Lâmpada apagada ou piscando",
    "arvore": "Árvore encobrindo a luz",
    "dano": "Poste ou luminária danificado",
    "outro": "Outro",
}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS postes (
    id INTEGER PRIMARY KEY,
    codigo TEXT NOT NULL UNIQUE,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    pixel TEXT NOT NULL,
    lampadas INTEGER,
    watts REAL
);
CREATE INDEX IF NOT EXISTS postes_pixel ON postes (pixel);
CREATE INDEX IF NOT EXISTS postes_posicao ON postes (lat, lon);
CREATE TABLE IF NOT EXISTS chamados (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    criado TEXT NOT NULL,
    atualizado TEXT NOT NULL,
    status TEXT NOT NULL,
    motivo TEXT NOT NULL,
    regiao TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    postes TEXT NOT NULL,
    pixels TEXT NOT NULL,
    medicao TEXT
);
"""


class ErroCadastro(ValueError):
    """Dados de postes ou de chamados inválidos."""


@contextmanager
def conectar():
    BANCO.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(BANCO, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        con.executescript(ESQUEMA)
        if "lampadas" not in {r["name"] for r in con.execute("PRAGMA table_info(postes)")}:
            con.execute("ALTER TABLE postes ADD COLUMN lampadas INTEGER")
            con.execute("ALTER TABLE postes ADD COLUMN watts REAL")
        with con:
            yield con
    finally:
        con.close()


def pixel_de(lat: float, lon: float) -> str:
    """Identificador global do pixel VIIRS que contém o ponto."""
    return f"{math.floor((NORTE - lat) / RES)},{math.floor((lon - OESTE) / RES)}"


# ---------- Postes ----------


def _numero(texto) -> float:
    return float(str(texto).strip().replace(",", "."))


def interpretar_postes(texto: str) -> list[tuple[str, float, float]]:
    """Lê CSV (codigo, latitude, longitude) ou GeoJSON de pontos."""
    texto = texto.lstrip("\ufeff").strip()
    if not texto:
        raise ErroCadastro("O arquivo está vazio.")
    brutos = []
    if texto.startswith("{"):
        try:
            for f in json.loads(texto)["features"]:
                if (f.get("geometry") or {}).get("type") != "Point":
                    continue
                p = {k.lower(): v for k, v in (f.get("properties") or {}).items()}
                lon, lat = f["geometry"]["coordinates"][:2]
                brutos.append((p.get("codigo") or p.get("id") or f.get("id"), lat, lon))
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            raise ErroCadastro("GeoJSON inválido: envie uma FeatureCollection de pontos.") from e
    else:
        cabecalho = texto.splitlines()[0]
        separador = max(";,\t", key=cabecalho.count)
        leitor = csv.DictReader(io.StringIO(texto), delimiter=separador)
        colunas = {(c or "").strip().lower(): c for c in leitor.fieldnames or []}
        achar = lambda *nomes: next((colunas[n] for n in nomes if n in colunas), None)  # noqa: E731
        lat, lon, cod = achar("latitude", "lat"), achar("longitude", "lon", "lng"), achar("codigo", "código", "id")
        if not lat or not lon:
            raise ErroCadastro("O CSV precisa ter as colunas latitude e longitude (e, de preferência, codigo).")
        brutos = [(r.get(cod) if cod else None, r[lat], r[lon]) for r in leitor]
    postes = []
    for n, (codigo, lat, lon) in enumerate(brutos, 1):
        try:
            y, x = _numero(lat), _numero(lon)
        except ValueError as e:
            raise ErroCadastro(f"Poste {n}: coordenada inválida.") from e
        if not (-90 <= y <= 90 and -180 <= x <= 180):
            raise ErroCadastro(f"Poste {n}: use latitude e longitude em graus decimais (WGS 84).")
        codigo = "" if codigo is None else str(codigo).strip()
        postes.append((codigo[:100] or f"{y:.6f},{x:.6f}", y, x))
    if not postes:
        raise ErroCadastro("Nenhum poste encontrado no arquivo.")
    return postes


def importar_postes(texto: str) -> dict:
    return gravar_postes([(c, y, x, None, None) for c, y, x in interpretar_postes(texto)])


def gravar_postes(postes: list[tuple]) -> dict:
    """Grava (codigo, lat, lon, lampadas, watts); atualiza os códigos já existentes."""
    with conectar() as con:
        con.executemany(
            "INSERT INTO postes (codigo, lat, lon, pixel, lampadas, watts) VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (codigo) DO UPDATE SET lat = excluded.lat, lon = excluded.lon, pixel = excluded.pixel, "
            "lampadas = coalesce(excluded.lampadas, lampadas), watts = coalesce(excluded.watts, watts)",
            [(c, y, x, pixel_de(y, x), n, w) for c, y, x, n, w in postes],
        )
        total = con.execute("SELECT count(*) FROM postes").fetchone()[0]
    return {"importados": len({p[0] for p in postes}), "total": total}


def listar_postes(oeste: float, sul: float, leste: float, norte: float, maximo: int) -> dict:
    with conectar() as con:
        linhas = con.execute(
            "SELECT id, codigo, lat, lon, lampadas, watts FROM postes WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ? LIMIT ?",
            (sul, norte, oeste, leste, maximo + 1),
        ).fetchall()
        total = con.execute("SELECT count(*) FROM postes").fetchone()[0]
    return {"postes": [dict(r) for r in linhas[:maximo]], "incompleto": len(linhas) > maximo, "total": total}


def pixels_com_poste(oeste: float, sul: float, leste: float, norte: float) -> set[str]:
    with conectar() as con:
        return {
            r["pixel"]
            for r in con.execute(
                "SELECT DISTINCT pixel FROM postes WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?",
                (sul, norte, oeste, leste),
            )
        }


# ---------- Chamados ----------


def _para_dict(r: sqlite3.Row) -> dict:
    d = dict(r)
    d.pop("pixels")
    d["postes"] = json.loads(d["postes"])
    d["medicao"] = json.loads(d["medicao"]) if d["medicao"] else None
    d["descricao"] = MOTIVOS[d["motivo"]]
    return d


def _inserir(con, motivo, regiao, lat, lon, postes, pixels, medicao, status="aberto") -> int:
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return con.execute(
        "INSERT INTO chamados (criado, atualizado, status, motivo, regiao, lat, lon, postes, pixels, medicao) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (agora, agora, status, motivo, regiao, lat, lon, json.dumps(postes), json.dumps(pixels),
         json.dumps(medicao) if medicao else None),
    ).lastrowid


def abrir_por_satelite(regiao: str, origem: dict, quedas: list[dict], status: str = "aberto") -> dict:
    """Um chamado por área com queda, das maiores para as menores.

    `origem` descreve a comparação e fica guardada na medição do chamado.
    Pula áreas que já têm chamado de satélite em andamento. O teto por verificação evita
    despejar centenas de chamados de uma vez; uma nova verificação abre os restantes.
    """
    novos, repetidos, restantes = 0, 0, 0
    with conectar() as con:
        con.execute("BEGIN IMMEDIATE")
        ocupados = set()
        for r in con.execute(
            "SELECT pixels FROM chamados WHERE motivo = 'satelite' AND status NOT IN (?, ?)", ENCERRADOS
        ):
            ocupados.update(json.loads(r["pixels"]))
        for q in quedas:
            if ocupados & set(q["pixels"]):
                repetidos += 1
                continue
            if novos == MAX_POR_VERIFICACAO:
                restantes += 1
                continue
            postes = []
            for p in q["pixels"]:
                postes += [r["codigo"] for r in con.execute("SELECT codigo FROM postes WHERE pixel = ? ORDER BY codigo", (p,))]
            medicao = origem | {
                k: q[k] for k in ("queda_pct", "radiancia", "referencia", "km2")
            }
            if q.get("persistente"):
                medicao["base"] = "última estação seca"
            _inserir(con, "satelite", regiao, q["lat"], q["lon"], postes, q["pixels"], medicao, status)
            novos += 1
    return {"abertos": novos, "repetidos": repetidos, "restantes": restantes}


def abrir_por_poste(poste_id: int, motivo: str) -> dict:
    if motivo not in MOTIVOS or motivo == "satelite":
        raise ErroCadastro("Motivo inválido.")
    with conectar() as con:
        con.execute("BEGIN IMMEDIATE")
        p = con.execute("SELECT * FROM postes WHERE id = ?", (poste_id,)).fetchone()
        if p is None:
            raise ErroCadastro("Poste não encontrado.")
        for r in con.execute(
            "SELECT id, postes FROM chamados WHERE motivo != 'satelite' AND status NOT IN (?, ?)", ENCERRADOS
        ):
            if json.loads(r["postes"]) == [p["codigo"]]:
                raise ErroCadastro(f"Este poste já tem o chamado nº {r['id']} em andamento.")
        novo = _inserir(con, motivo, "", p["lat"], p["lon"], [p["codigo"]], [p["pixel"]], None)
        return _para_dict(con.execute("SELECT * FROM chamados WHERE id = ?", (novo,)).fetchone())


def listar() -> list[dict]:
    with conectar() as con:
        return [_para_dict(r) for r in con.execute("SELECT * FROM chamados ORDER BY id DESC")]


def mudar_status(chamado_id: int, status: str) -> dict | None:
    if status not in STATUS:
        raise ErroCadastro("Status inválido.")
    agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with conectar() as con:
        con.execute("UPDATE chamados SET status = ?, atualizado = ? WHERE id = ?", (status, agora, chamado_id))
        r = con.execute("SELECT * FROM chamados WHERE id = ?", (chamado_id,)).fetchone()
        return _para_dict(r) if r else None


def exportar_csv() -> str:
    def seguro(v):  # impede que planilhas executem o texto como fórmula
        return f"'{v}" if isinstance(v, str) and v[:1] in "=+-@\t\r" and v else v

    saida = io.StringIO()
    w = csv.writer(saida)
    w.writerow(["numero", "aberto_em", "atualizado_em", "status", "motivo", "regiao", "latitude", "longitude",
                "queda_pct", "medido_em", "comparado_com", "area_km2", "postes"])
    for c in listar():
        m = c["medicao"] or {}
        w.writerow([seguro(v) for v in (
            c["id"], c["criado"], c["atualizado"], c["status"], c["descricao"], c["regiao"], c["lat"], c["lon"],
            round(m["queda_pct"], 1) if m else "", m.get("mes") or m.get("ate", ""),
            m.get("comparado") or m.get("base") or ("90 dias anteriores" if m else ""),
            round(m["km2"], 3) if m else "", " | ".join(c["postes"]))])
    return "\ufeff" + saida.getvalue()
