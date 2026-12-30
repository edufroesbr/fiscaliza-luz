import json
import shutil
from datetime import datetime, timedelta, timezone

import av
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import chamados, envios, verificador
from app.main import app

LAT, LON = -15.8200, -47.9110
GRAU = 1 / 110574
PAINEL = {"X-Painel": "1"}


def gravar(caminho, codec="libx264", largura=1280, altura=432, segundos=20, fundo=20, formato=None):
    with av.open(str(caminho), "w", format=formato) as saida:
        faixa = saida.add_stream(codec, rate=5)
        c = faixa.codec_context
        c.width, c.height, c.pix_fmt = largura, altura, "gbrp" if codec == "magicyuv" else "yuv420p"
        for _ in range(segundos * 5):
            img = np.full((altura, largura, 3), fundo, "u1")
            img[60:72, 300:312] = 255
            saida.mux(faixa.encode(av.VideoFrame.from_ndarray(img, format="rgb24")))
        saida.mux(faixa.encode())
    return caminho.read_bytes()


def trajeto(tamanho, tipo="mp4", **outros):
    return {
        "tipo": tipo,
        "tamanho": tamanho,
        "inicio": datetime.now(timezone.utc).isoformat(),
        "autorizo": True,
        "pontos": [{"t": s * 1000, "lat": LAT + s * 10 * GRAU, "lon": LON, "precisao": 5} for s in range(21)],
    } | outros


@pytest.fixture
def cliente(monkeypatch, tmp_path):
    monkeypatch.setattr(chamados, "BANCO", tmp_path / "t.db")
    monkeypatch.setattr(verificador, "ENTRADA", tmp_path / "entrada")
    monkeypatch.setattr(verificador, "SAIDA", tmp_path / "saida")
    monkeypatch.setattr(shutil, "disk_usage", lambda _: type("D", (), {"free": 50_000_000_000}))
    verificador.SAIDA.mkdir()
    chamados.importar_postes(
        "codigo,lat,lon\n" + "\n".join(f"P{m},{LAT + m * GRAU:.7f},{LON + 0.00006:.7f}" for m in range(40, 160, 30))
    )
    c = TestClient(app)
    codigo = c.post("/api/convites", json={"nome": "motorista 01"}, headers=PAINEL).json()["codigo"]
    c.headers["X-Convite"] = codigo
    return c


def enviar(cliente, dados, **outros):
    r = cliente.post("/ronda/envio", json=trajeto(len(dados), **outros))
    assert r.status_code == 200, r.text
    envio, n = r.json()["id"], 0
    while n < len(dados):
        r = cliente.put(f"/ronda/envio/{envio}?posicao={n}", content=dados[n : n + envios.PARTE_MAX])
        if r.status_code != 200:
            return envio, r
        n = r.json()["recebido"]
    return envio, r


def concluir(cliente):
    for origem in verificador.pendentes():
        verificador.verificar(origem)
    envios.processar()
    return cliente.get("/ronda/envio").json()[0]


@pytest.mark.parametrize(("tipo", "codec"), [("mp4", "libx264"), ("webm", "libvpx")])
def test_envio_completo_analisa_e_apaga_tudo(cliente, tmp_path, tipo, codec):
    dados = gravar(tmp_path / f"a.{tipo}", codec)
    _, r = enviar(cliente, dados, tipo=tipo)
    assert r.json()["completo"]
    e = concluir(cliente)
    assert e["estado"] == "analisado" and e["postes"] > 0
    assert not list(verificador.ENTRADA.iterdir()) and not list(verificador.SAIDA.iterdir())
    with envios.conectar() as con:
        assert con.execute("SELECT pontos FROM envios").fetchone()["pontos"] is None


def test_sem_convite_ou_com_convite_cancelado(cliente):
    assert cliente.post("/ronda/envio", content=b"x" * 5_000_000, headers={"X-Convite": "errado"}).status_code == 401
    assert cliente.get("/ronda/envio", headers={"X-Convite": ""}).status_code == 401
    c = cliente.get("/api/convites").json()[0]
    assert "codigo" not in c and "resumo" not in c
    assert cliente.delete(f"/api/convites/{c['id']}").status_code == 403
    cliente.delete(f"/api/convites/{c['id']}", headers=PAINEL)
    assert cliente.get("/ronda/envio").status_code == 401


def test_convite_vencido(cliente):
    with envios.conectar() as con:
        con.execute("UPDATE convites SET validade = '2020-01-01T00:00:00+00:00'")
    assert cliente.get("/ronda/envio").status_code == 401


@pytest.mark.parametrize("dados", [b"MZ" + b"\0" * 20_000, b"<html><script>" + b" " * 20_000, b"%PDF-1.7" + b"\0" * 20_000])
def test_arquivo_disfarcado_e_recusado_na_primeira_parte(cliente, dados):
    _, r = enviar(cliente, dados)
    assert r.status_code == 415
    assert not list(verificador.ENTRADA.iterdir())


def test_video_quebrado_nao_derruba_a_fila(cliente, tmp_path):
    enviar(cliente, b"\0\0\0\x18ftypmp42" + np.random.default_rng(1).bytes(50_000))
    e = concluir(cliente)
    assert e["estado"] == "recusado" and e["motivo"]
    assert not list(verificador.ENTRADA.iterdir()) and not list(verificador.SAIDA.iterdir())


@pytest.mark.parametrize(
    ("opcoes", "motivo"),
    [
        ({"largura": 640, "altura": 360}, 11),
        ({"fundo": 180}, 13),
        ({"segundos": 1}, 14),
        ({"codec": "mpeg4"}, 10),
        ({"codec": "ffv1", "formato": "matroska"}, 10),
        ({"codec": "magicyuv", "formato": "avi"}, 10),
    ],
)
def test_so_aceita_o_que_a_pagina_grava(tmp_path, opcoes, motivo):
    arquivo = tmp_path / ("a.webm" if "formato" in opcoes else "a.mp4")
    gravar(arquivo, **opcoes)
    assert verificador.converter(arquivo, tmp_path / "s") == motivo


def test_trajeto_e_autorizacao(cliente):
    def codigo(**outros):
        return cliente.post("/ronda/envio", json=trajeto(50_000) | outros).status_code

    p = trajeto(1)["pontos"]
    assert codigo(autorizo=False) == 422
    assert codigo(tamanho=envios.VIDEO_MAX + 1) == 422
    assert codigo(pontos=[q | {"lat": -23.5, "lon": -46.6} for q in p]) == 422
    assert codigo(pontos=[q | {"lat": LAT} for q in p]) == 422
    assert codigo(pontos=[q | {"lat": LAT + 0.1 * (i % 2)} for i, q in enumerate(p)]) == 422
    assert codigo(inicio=(datetime.now(timezone.utc) - timedelta(days=30)).isoformat()) == 422
    assert cliente.post("/ronda/envio", content=b"[" * (envios.TRAJETO_MAX + 1)).status_code == 413


def test_limites_e_retomada(cliente, monkeypatch):
    envio = cliente.post("/ronda/envio", json=trajeto(3_000_000)).json()["id"]
    url = f"/ronda/envio/{envio}"
    marca = b"\0\0\0\x18ftyp"
    assert cliente.put(f"{url}?posicao=0", content=b"x" * (envios.PARTE_MAX + 1)).status_code == 413
    assert cliente.put(f"{url}?posicao=0", content=marca + b"x" * 992).json()["recebido"] == 1000
    # Parte repetida ou fora de ordem não grava nada e devolve de onde continuar.
    assert cliente.put(f"{url}?posicao=0", content=marca).json()["recebido"] == 1000
    assert cliente.put(f"{url}?posicao=5000", content=b"x").json()["recebido"] == 1000
    monkeypatch.setattr(envios, "GUARDADO_MAX", 1000)
    assert cliente.post("/ronda/envio", json=trajeto(50_000)).status_code == 507
    monkeypatch.undo()


def test_limite_por_dia(cliente, monkeypatch):
    monkeypatch.setattr(envios, "POR_DIA", 2)
    codigos = [cliente.post("/ronda/envio", json=trajeto(50_000)).status_code for _ in range(3)]
    assert codigos == [200, 200, 429]


def test_um_voluntario_nao_alcanca_o_envio_do_outro(cliente):
    envio = cliente.post("/ronda/envio", json=trajeto(50_000)).json()["id"]
    outro = cliente.post("/api/convites", json={"nome": "motorista 02"}, headers=PAINEL).json()["codigo"]
    h = {"X-Convite": outro}
    assert cliente.get("/ronda/envio", headers=h).json() == []
    assert cliente.delete(f"/ronda/envio/{envio}", headers=h).status_code == 404
    assert cliente.put(f"/ronda/envio/{envio}?posicao=0", content=b"x", headers=h).status_code == 404
    assert cliente.delete(f"/ronda/envio/{envio}").status_code == 200


def test_saida_do_verificador_nao_e_confiavel(cliente, tmp_path):
    dados = gravar(tmp_path / "a.mp4")
    envio, _ = enviar(cliente, dados)
    (verificador.SAIDA / f"{envio}.quadros").write_bytes(b"x" * 1000)
    (verificador.SAIDA / f"{envio}.json").write_text(json.dumps({"ok": True}))
    envios.processar()
    assert cliente.get("/ronda/envio").json()[0]["estado"] == "recusado"


def test_poste_so_aparece_depois_de_duas_noites(cliente):
    def noite(dia, situacao):
        with envios.conectar() as con:
            con.execute("INSERT INTO leituras VALUES (?,?,?,?)", (dia, "P40", dia, situacao))
        return [p["codigo"] for p in cliente.get("/api/passagens").json()]

    assert noite("2026-12-01", "suspeito") == []
    assert noite("2026-12-02", "suspeito") == ["P40"]
    assert noite("2026-12-03", "aceso") == []
