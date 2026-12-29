import base64
import struct

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import analise, chamados, fontes, importar_bdgd
from app.main import app

QUADRADO = {"type": "Polygon", "coordinates": [[[-49.3, -16.7], [-49.2, -16.7], [-49.2, -16.6], [-49.3, -16.6], [-49.3, -16.7]]]}


@pytest.fixture
def cliente(monkeypatch, tmp_path):
    monkeypatch.setattr(chamados, "BANCO", tmp_path / "t.db")
    comps = {
        m: fontes.Composicao(m, v, f"{m}.rad", f"{m}.n")
        for m, v in [("2015-06", "vcm"), ("2024-06", "ecm"), ("2025-06", "ecm")]
    }
    monkeypatch.setattr(fontes, "catalogo", lambda: comps)

    def ler(chave, j):
        a = np.full((j.altura, j.largura), 20.0, "float32")
        if chave.endswith(".n"):
            a[:] = 8
            a[0, 0] = 0
        elif chave.startswith("2025"):
            a[10, 10] = 2
        return a

    monkeypatch.setattr(fontes, "_ler", ler)
    return TestClient(app)


def test_catalogo_exige_os_dois_arquivos():
    base = "composites/npp_{}_ops/DNB_npp_{}01-{}30_global_{}_v10_ops.{}.tif"
    nomes = lambda m, v, *ts: [base.format(m, m, m, v, t) for t in ts]  # noqa: E731
    c = fontes.interpretar_catalogo(
        nomes("201710", "vcm-slcorr", "avg_rade9")
        + nomes("202410", "ecmslcfg", "avg_rade9", "n_cf")
        + nomes("202410", "ecmcfg", "avg_rade9", "n_cf")
        + nomes("202506", "ecm-slcorr", "avg_rade9", "n_cf")
        + nomes("202506", "ecm-slexcl", "avg_rade9", "n_cf")
    )
    assert list(c) == ["2024-10", "2025-06"]
    assert "ecmslcfg" in c["2024-10"].radiancia
    assert "slcorr" in c["2025-06"].radiancia


def test_area_dos_pixels_confere_com_a_esfera():
    j = fontes.Janela.de_limites(0, 0, 1, 1)
    # 1° × 1° no equador: ~12.364 km² na esfera; a janela inclui até um pixel extra por lado.
    esperado = 12364 * (j.largura * j.altura) / 240**2
    assert analise.areas_km2(j).sum() == pytest.approx(esperado, rel=0.001)


def test_faixas_somam_cem_e_incluem_negativos():
    j = fontes.Janela(0, 18000, 6, 1)
    rad = np.array([[-0.2, 0.5, 1, 19, 50, np.nan]], "float32")
    f = analise.faixas(rad, np.ones((1, 6), bool), analise.areas_km2(j))
    assert [round(x["pct"]) for x in f] == [40, 20, 20, 0, 20]


def test_regiao_menor_que_um_pixel():
    g = {"type": "Polygon", "coordinates": [[[-49.3, -16.7], [-49.2999, -16.7], [-49.2999, -16.6999], [-49.3, -16.7]]]}
    assert analise.mascara(g, analise.janela_da_geometria(g)).sum() >= 1


def test_analise_encontra_vazio_e_perda(cliente):
    r = cliente.post("/api/analise", json={"geometria": QUADRADO, "mes": "2025-06", "comparar": "2024-06"})
    assert r.status_code == 200
    d = r.json()
    assert {p["tipo"] for p in d["pontos"]} == {"vazio", "perda"}
    g = d["grade"]
    for p in d["pontos"]:
        assert p["lat"] == pytest.approx(g["norte"] - 10.5 * g["res"], abs=1e-5)
        assert p["lon"] == pytest.approx(g["oeste"] + 10.5 * g["res"], abs=1e-5)
    assert d["comparacao"]["variacao_pct"] < 0
    assert d["avisos"] == []
    grade = np.frombuffer(base64.b64decode(g["atual"]), "<f4")
    assert grade.size == g["largura"] * g["altura"]


def test_avisa_versoes_e_estacoes_diferentes(cliente):
    r = cliente.post("/api/analise", json={"geometria": QUADRADO, "mes": "2025-06", "comparar": "2015-06"})
    assert "versões diferentes" in r.json()["avisos"][0]


def test_sem_noite_limpa(cliente, monkeypatch):
    monkeypatch.setattr(fontes, "_ler", lambda c, j: np.zeros((j.altura, j.largura), "float32"))
    r = cliente.post("/api/analise", json={"geometria": QUADRADO, "mes": "2025-06"})
    assert r.status_code == 422


def test_serie(cliente):
    r = cliente.post("/api/serie", json={"geometria": QUADRADO, "mes_do_ano": 6})
    assert [p["mes"] for p in r.json()] == ["2015-06", "2024-06", "2025-06"]


@pytest.mark.parametrize(
    "geometria",
    [
        {},
        {"type": "Point", "coordinates": [0, 0]},
        {"type": "Polygon", "coordinates": []},
        {"type": "Polygon", "coordinates": [[["a", 1]]]},
        {"type": "Polygon", "coordinates": [0, 0]},
        {"type": "Polygon", "coordinates": [[[0, 0], [200, 0], [0, 1], [0, 0]]]},
        {"type": "Polygon", "coordinates": [[[0, 0], [1, 1]]]},
        {"type": "Polygon", "coordinates": [[[-60, -30], [-40, -30], [-40, 0], [-60, 0], [-60, -30]]]},
        {"type": "Polygon", "coordinates": [[[0, -80], [1, -80], [1, -79], [0, -80]]]},
    ],
)
def test_geometria_invalida(cliente, geometria):
    r = cliente.post("/api/analise", json={"geometria": geometria, "mes": "2025-06"})
    assert r.status_code == 422, r.text
    assert isinstance(r.json()["detail"], str)


def test_mes_inexistente(cliente):
    assert cliente.post("/api/analise", json={"geometria": QUADRADO, "mes": "1999-01"}).status_code == 404


VERIFICAR = {"geometria": QUADRADO, "regiao": "Teste", "mes": "2025-06", "comparar": "2024-06"}


def test_verificacao_abre_chamado_com_os_postes_da_area(cliente):
    j = analise.janela_da_geometria(QUADRADO)
    lat, lon = j.norte - 10.5 * fontes.RES, j.oeste + 10.5 * fontes.RES
    csv = f"codigo;latitude;longitude\nP1;{lat};{lon}\nP2;{str(lat).replace('.', ',')};{lon}\nLONGE;{lat};{lon + 0.01}\n"
    assert cliente.post("/api/postes", json=csv).json() == {"importados": 3, "total": 3}

    assert cliente.post("/api/verificacoes", json=VERIFICAR).json() == {"abertos": 1, "repetidos": 0, "restantes": 0}
    (c,) = cliente.get("/api/chamados").json()
    assert c["postes"] == ["P1", "P2"]
    assert c["medicao"]["queda_pct"] == pytest.approx(90)

    # Não duplica enquanto está em andamento; reabre depois de encerrado.
    assert cliente.post("/api/verificacoes", json=VERIFICAR).json() == {"abertos": 0, "repetidos": 1, "restantes": 0}
    assert cliente.patch(f"/api/chamados/{c['id']}", json={"status": "resolvido"}).status_code == 200
    assert cliente.post("/api/verificacoes", json=VERIFICAR).json()["abertos"] == 1


def test_verificacao_exige_mes_anterior(cliente):
    r = cliente.post("/api/verificacoes", json=VERIFICAR | {"mes": "2024-06", "comparar": "2025-06"})
    assert r.status_code == 422


def test_queda_geral_da_regiao_nao_vira_queda_local():
    antes = np.full((20, 20), 20.0, "float32")
    rad = antes * 0.65  # tudo caiu 35%
    rad[5, 5] = 4
    todos, noites = np.ones_like(antes, bool), np.full_like(antes, 9)
    sel = analise.perdas(rad, antes, todos, noites, noites, 30)
    assert np.argwhere(sel).tolist() == [[5, 5]]
    assert not analise.perdas(rad, antes, todos, noites * 0 + 2, noites, 30).any()


def test_chamado_por_poste(cliente):
    cliente.post("/api/postes", json="id,lat,lon\n=X,-16.65,-49.25")
    area = {"oeste": -50, "leste": -49, "sul": -17, "norte": -16}
    (p,) = cliente.get("/api/postes", params=area).json()["postes"]
    pedido = {"poste_id": p["id"], "motivo": "arvore"}
    assert cliente.post("/api/chamados", json=pedido).json()["descricao"] == "Árvore encobrindo a luz"
    assert "já tem o chamado" in cliente.post("/api/chamados", json=pedido).json()["detail"]
    assert ",'=X" in cliente.get("/api/chamados.csv").text


def test_importa_geojson():
    texto = '{"features":[{"properties":{"codigo":7},"geometry":{"type":"Point","coordinates":[-49.2,-16.6]}}]}'
    assert chamados.interpretar_postes(texto) == [("7", -16.6, -49.2)]


@pytest.mark.parametrize("texto", ["", "a,b\n1,2", "lat,lon\nx,1", "lat,lon\n680000,8160000", "lat,lon", "{}"])
def test_postes_invalidos(cliente, texto):
    assert cliente.post("/api/postes", json=texto).status_code == 422


def test_teto_por_verificacao_nao_esconde_as_demais(cliente):
    q = [
        {"pixels": [f"{i},0"], "lat": 0, "lon": 0, "queda_pct": 50, "radiancia": 1, "referencia": 2, "km2": 0.2}
        for i in range(40)
    ]
    args = ("Teste", {"mes": "2025-06", "comparado": "2024-06"}, q)
    assert chamados.abrir_por_satelite(*args) == {"abertos": 30, "repetidos": 0, "restantes": 10}
    assert chamados.abrir_por_satelite(*args) == {"abertos": 10, "repetidos": 30, "restantes": 0}


def test_bdgd_soma_lampadas_ativas_por_poste(cliente):
    wkb = struct.pack("<BIdd", 1, 1, -47.9, -15.8)
    pips = {
        "PN_CON": np.array(["A", "A", "A", "SEM_POSTE"], object),
        "SIT_ATIV": np.array(["AT", "AT", "DS", "AT"], object),
        "POT_LAMP": np.array([100.0, 50.0, 400.0, 70.0]),
    }
    postes = importar_bdgd.agrupar(pips, {"A": wkb})
    assert postes == [("A", -15.8, -47.9, 2, 150.0)]
    chamados.gravar_postes(postes)
    # Reimportar por CSV, sem dados de lâmpada, não apaga os que já existem.
    chamados.importar_postes("codigo,lat,lon\nA,-15.8,-47.9")
    (p,) = chamados.listar_postes(-48, -16, -47, -15, 10)["postes"]
    assert (p["lampadas"], p["watts"]) == (2, 150.0)
