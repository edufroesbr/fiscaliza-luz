from datetime import date, datetime, timedelta

import numpy as np
import pytest

from app import chamados, diario, fontes, noaa

J = fontes.Janela.de_limites(-47.95, -15.85, -47.85, -15.75)
DENTRO = np.ones((J.altura, J.largura), bool)


def noites(n=30, seed=0):
    """Cidade estável, com luar, oscilação geral, ruído e nuvens."""
    r = np.random.default_rng(seed)
    base = np.full(DENTRO.shape, 40.0)
    base[:6] = 0.5  # área escura, usada para medir o luar
    pilha = np.array(
        [
            base * r.uniform(0.9, 1.1) * r.normal(1, 0.08, base.shape) + r.uniform(0, 5)
            for _ in range(n)
        ],
        "float32",
    )
    pilha[r.random(pilha.shape) < 0.2] = np.nan
    return pilha


def test_cidade_estavel_nao_gera_alerta():
    assert not diario.detectar(noites(), DENTRO)["queda"].any()


def test_quadra_apagada_gera_alerta_so_nela():
    pilha = noites()
    pilha[-10:, 12:14, 12:14] = (pilha[-10:, 12:14, 12:14]) * 0.4
    queda = diario.detectar(pilha, DENTRO)["queda"]
    assert queda[12:14, 12:14].all() and queda.sum() == 4


def test_uma_noite_ruim_nao_basta():
    pilha = noites()
    pilha[-1, 12:14, 12:14] = 0
    assert not diario.detectar(pilha, DENTRO)["queda"].any()


def test_historico_curto_nao_alerta():
    pilha = noites(9)
    pilha[-3:, 12, 12] = 0
    assert not diario.detectar(pilha, DENTRO)["queda"].any()
    assert not diario.detectar(np.empty((0, *DENTRO.shape), "float32"), DENTRO)["queda"].any()


def test_reamostrar_poe_o_valor_no_pixel_certo():
    y, x = 10, 7
    lat = J.norte - (np.arange(J.altura) + 0.5) * fontes.RES
    lon = J.oeste + (np.arange(J.largura) + 0.5) * fontes.RES
    lons, lats = np.meshgrid(lon, lat)
    v = np.zeros(lats.shape)
    v[y, x] = 9
    grade = noaa.reamostrar(lats.ravel(), lons.ravel(), v.ravel(), J)
    assert grade[y, x] == pytest.approx(9) and np.nansum(grade) == pytest.approx(9)
    longe = noaa.reamostrar(lats.ravel() + 1, lons.ravel(), v.ravel(), J)
    assert np.isnan(longe).all()


def test_verificar_abre_chamado_a_confirmar(monkeypatch, tmp_path):
    monkeypatch.setattr(chamados, "BANCO", tmp_path / "t.db")
    monkeypatch.setattr(diario, "_regiao", lambda c: (J, DENTRO))
    destino = diario.pasta("1")
    destino.mkdir(parents=True)
    pilha = noites()
    pilha[-10:, 12:14, 12:14] *= 0.3
    for n, camada in enumerate(pilha):
        quando = datetime(2026, 10, 1, 4, 30) + timedelta(days=n)
        np.savez(destino / f"{quando:%Y%m%dT%H%M%S}_n20.npz", radiancia=camada)
    assert diario.verificar("1", "Teste", abrir=False)["locais"] == 1
    assert chamados.listar() == []
    assert diario.verificar("1", "Teste")["abertos"] == 1
    assert diario.verificar("1", "Teste")["repetidos"] == 1
    (c,) = chamados.listar()
    assert c["status"] == "a confirmar"
    assert c["medicao"]["tipo"] == "diario" and c["medicao"]["ate"] == "2026-10-30"
    assert "90 dias anteriores" in chamados.exportar_csv()


def test_ignora_queda_onde_nao_ha_poste(monkeypatch, tmp_path):
    monkeypatch.setattr(chamados, "BANCO", tmp_path / "t.db")
    monkeypatch.setattr(diario, "_regiao", lambda c: (J, DENTRO))
    pilha = noites()
    pilha[-10:, 12, 12] *= 0.3
    pilha[-10:, 18, 18] *= 0.3
    datas = [datetime(2026, 10, 1) + timedelta(days=n) for n in range(len(pilha))]
    monkeypatch.setattr(diario, "carregar", lambda *a: (datas, pilha, ["n20"] * len(datas)))
    assert diario.verificar("1", "Teste", abrir=False)["locais"] == 2
    lat, lon = J.norte - 12.5 * fontes.RES, J.oeste + 12.5 * fontes.RES
    chamados.gravar_postes([("P1", lat, lon, 1, 100.0)])
    r = diario.verificar("1", "Teste")
    assert (r["locais"], r["sem_poste"], r["abertos"]) == (1, 1, 1)
    assert chamados.listar()[0]["postes"] == ["P1"]


def test_coleta_so_marca_a_noite_quando_esta_completa(monkeypatch, tmp_path):
    p = noaa.Passagem("n20", datetime(2026, 10, 1, 4, 30), np.zeros(DENTRO.shape, "float32"), 100)
    for resposta, marcada in ((([p], True), True), (([], False), False)):
        monkeypatch.setattr(noaa, "passagens_da_noite", lambda *a, r=resposta: r)
        pasta = tmp_path / str(marcada)
        pasta.mkdir()
        assert diario._coletar("n20", date(2026, 10, 1), J, pasta) is None
        assert (pasta / "2026-10-01_n20.ok").exists() == marcada


def test_contorno_do_granulo():
    granulo = np.array([[-60, -10], [-35, -12], [-37, -17], [-62, -15]], "float64")
    assert noaa.toca_contorno(granulo, J)
    assert not noaa.toca_contorno(granulo + [0, 10], J)
    assert not noaa.toca_contorno(granulo + [40, 0], J)


def test_referencia_acha_queda_mais_antiga_que_o_periodo():
    pilha = noites()
    referencia = np.nanmedian(pilha, axis=0)
    pilha[:, 12, 12] *= 0.68  # apagado desde antes da primeira noite lida
    assert not diario.detectar(pilha, DENTRO)["queda"].any()
    d = diario.detectar(pilha, DENTRO, referencia=referencia)
    assert d["persistente"][12, 12] and d["queda"][12, 12]
    assert d["queda"].sum() <= 2
    assert 0.6 < d["atual"][12, 12] / d["historico"][12, 12] < 0.75


def test_filtro_de_nuvens_pela_imagem():
    from app import referencia

    modelo = np.random.default_rng(1).uniform(10, 80, (40, 40))
    dentro = np.ones_like(modelo, bool)
    passagem = modelo.copy()
    passagem[:, :20] = 45  # nuvem espessa: some o desenho das luzes
    x = referencia.sem_nuvens(passagem, modelo, dentro)
    assert np.isnan(x[:, :14]).all() and np.isfinite(x[:, 26:]).all()


def test_alinhamento_desconta_deslocamento_e_preserva_falha():
    from app import alinhar

    y, x = np.mgrid[:30, :30]
    referencia = 40 + 20 * np.sin(x / 3) + 15 * np.cos(y / 4)
    deslocada = 40 + 20 * np.sin((x + 0.4) / 3) + 15 * np.cos((y - 0.3) / 4)
    deslocada[15, 15] *= 0.7
    r = deslocada / alinhar.esperado(deslocada, referencia)
    assert abs(r[15, 15] - 0.7) < 0.03
    longe = np.ones_like(r, bool)
    longe[:3] = longe[-3:] = longe[:, :3] = longe[:, -3:] = longe[12:19, 12:19] = False
    assert np.abs(r[longe] - 1).max() < 0.05


def test_blocos_da_ronda():
    from app import exportar_ronda

    assert exportar_ronda.blocos([(-15.79001, -47.88, 2), (-15.795, -47.89, None)]) == {
        "-790_-2394": [-1579001, -4788000, 2],
        "-790_-2395": [-1579500, -4789000, 1],
    }


def test_vistoria_exige_os_dois_satelites(monkeypatch, tmp_path):
    rng = np.random.default_rng(3)
    y, x = np.mgrid[:30, :30]
    referencia = 40 + 20 * np.sin(x / 3) + 15 * np.cos(y / 4)
    np.savez(tmp_path / "1.npz", radiancia=referencia, local=np.ones_like(referencia))
    monkeypatch.setattr(diario, "REFERENCIAS", tmp_path)
    satelites = ["n20", "n21"] * 15
    camadas = referencia * rng.normal(1, 0.02, (30, 30, 30))
    camadas[:, 10, 10] *= 0.6  # os dois veem
    camadas[::2, 20, 20] *= 0.4  # só o NOAA-20 vê
    dentro = np.ones((30, 30), bool)
    j = fontes.Janela(0, 0, 30, 30)
    achados = [q["pixels"] for q in diario.em_observacao("1", camadas, satelites, j, dentro)]
    assert [f"{j.linha + 10},{j.coluna + 10}"] in achados
    assert [f"{j.linha + 20},{j.coluna + 20}"] not in achados


def test_cadastro_incompleto_nao_descarta_o_plano_piloto():
    assert diario.cadastro_incompleto("5300108", {"lat": -15.7718, "lon": -47.8858})
    assert not diario.cadastro_incompleto("5300108", {"lat": -15.82, "lon": -48.10})
    assert not diario.cadastro_incompleto("3550308", {"lat": -15.7718, "lon": -47.8858})
