from datetime import datetime, timedelta, timezone

import numpy as np

from app import exportar_ronda, fontes, imagens, publicar

AGORA = datetime(2026, 12, 29, tzinfo=timezone.utc)


def issue(estado, dias=0, motivo=None, pixels="1,2; 1,3"):
    return {
        "state": estado,
        "state_reason": motivo,
        "closed_at": (AGORA - timedelta(days=dias)).isoformat().replace("+00:00", "Z") if dias else None,
        "body": f"texto\n<!-- pixels: {pixels} -->\n",
    }


def test_nao_repete_area_em_andamento():
    def ocupados(*i):
        return publicar.pixels_em_andamento(list(i), AGORA)

    assert ocupados(issue("open")) == {"1,2", "1,3"}
    assert ocupados(issue("closed", 10, "completed")) == {"1,2", "1,3"}
    assert ocupados(issue("closed", 40, "completed")) == set()
    assert ocupados(issue("closed", 40, "not_planned")) == {"1,2", "1,3"}
    assert ocupados({"state": "open", "body": None}) == set()


def test_corpo_leva_marca_imagens_e_aviso():
    queda = {"lat": -16.0125, "lon": -48.0125, "queda_pct": 34.2, "pixels": ["1,2"]}
    poucos = [{"codigo": "A", "lat": -16.0, "lon": -48.0, "lampadas": 2}]
    muitos = [{"codigo": "A", "lat": -16.0, "lon": -48.0, "lampadas": 40}]
    corpo = publicar.corpo_da_issue("5300108", queda, poucos, AGORA, ["a.jpg", "b.jpg"])
    enderecos = [f"https://github.com/x/y/blob/alertas/imagens/2026-12-29_1-2_{n}.jpg?raw=true" for n in "ab"]
    assert publicar.imagens_da_issue(publicar.corpo_da_issue("1", queda, poucos, AGORA, enderecos)) == [
        "imagens/2026-12-29_1-2_a.jpg",
        "imagens/2026-12-29_1-2_b.jpg",
    ]
    assert "a.jpg" in corpo and "b.jpg" in corpo and "Atenção" in corpo and "Ilumina DF" in corpo
    assert publicar.pixels_em_andamento([{"state": "open", "body": corpo}], AGORA) == {"1,2"}
    assert "Atenção" not in publicar.corpo_da_issue("5300108", queda, muitos, AGORA, ["a", "b"])
    assert "34%" in publicar.texto_do_chamado(queda, muitos, AGORA)


def test_quadricula_e_faixa_vizinha(monkeypatch):
    assert imagens.quadricula(-23.55, -46.63) == (23, "K", "LP")
    pedidos = []

    class Resposta:
        text = ""

        def raise_for_status(self):
            pass

    monkeypatch.setattr(imagens.requests, "get", lambda u, params, timeout: pedidos.append(params["prefix"]) or Resposta())
    assert list(imagens._cenas(-16.0125, -48.0125, 1)) == []
    assert {p.split("/")[2] for p in pedidos} == {"K", "L"}


def test_imagens_sem_foto_disponivel(monkeypatch, tmp_path):
    monkeypatch.setattr(imagens, "foto_nitida", lambda limites: None)
    monkeypatch.setattr(imagens, "foto_diurna", lambda limites: None)
    pixel = f"{round((fontes.NORTE + 16) / fontes.RES)},{round((-48 - fontes.OESTE) / fontes.RES)}"
    a, b = tmp_path / "a.jpg", tmp_path / "b.jpg"
    assert imagens.mapa_dos_postes(a, [pixel], [], []) is None
    j = fontes.Janela.de_limites(-48.1, -16.1, -47.9, -15.9)
    vazio = np.full((j.altura, j.largura), np.nan)
    imagens.antes_e_depois(b, [pixel], vazio, vazio, j, 50)
    assert a.stat().st_size > 5000 and b.stat().st_size > 5000


def test_bloco_sem_dados_da_esri():
    bloco = np.full((256, 256, 3), 204, "uint8")
    bloco[100:120, 60:200] = 255  # texto do aviso
    bloco[0, 0] = (200, 20, 20)
    assert imagens._sem_dados(bloco)
    assert not imagens._sem_dados(np.random.default_rng(0).integers(0, 255, (256, 256, 3)).astype("uint8"))


def test_area_sem_poste_so_entra_onde_o_cadastro_e_incompleto(monkeypatch):
    monkeypatch.setattr(publicar, "_postes", lambda pixels: [])
    q = {"pixels": ["1,2"], "queda_pct": 40.0, "lat": -15.77, "lon": -47.88, "persistente": False}
    assert publicar.areas_para_vistoria([q | {"incompleto": False}], []) == []
    (area,) = publicar.areas_para_vistoria([q | {"incompleto": True}], [])
    assert area["incompleto"] and area["recente"]
    corpo = publicar.corpo_da_issue("5300108", q | {"incompleto": True}, [], datetime(2026, 12, 1), ["a", "b"])
    assert "0 postes" not in corpo and "não mostra todos os postes" in corpo


def test_cobertos_ignora_ponte_e_passarela_elevada():
    anel = [[-47.9, -15.8], [-47.8, -15.8], [-47.9, -15.8]]
    feicoes = [{"attributes": {"oea_tipo": t}, "geometry": {"rings": [anel]}} for t in ("VIADUTO", "PONTE", "PASSARELA")]
    assert exportar_ronda.cobertos(feicoes) == [[-1580000, -4790000, -1580000, -4780000, -1580000, -4790000]]
