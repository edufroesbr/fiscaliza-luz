import numpy as np

from app import trajeto

LAT, LON = -15.8200, -47.9110
GRAU = 1 / 110574


def _cena(apagados, quadros_por_segundo=2):
    """Carro a 10 m/s para o norte; postes a cada 30 m, 6 m à direita."""
    pontos = [
        {"t": s * 1000, "lat": LAT + s * 10 * GRAU, "lon": LON, "precisao": 5} for s in range(31)
    ]
    lon = LON + 6 / (111320 * np.cos(np.radians(LAT)))
    postes = np.array([[LAT + m * GRAU, lon] for m in range(40, 280, 30)])
    rng = np.random.default_rng(1)
    quadros = []
    for t in range(0, 30000, 1000 // quadros_por_segundo):
        img = rng.integers(0, 60, (120, 400)).astype(np.uint8)
        a, b, rumo = next(q for q in trajeto.caminho(pontos) if q[0]["t"] <= t <= q[1]["t"])
        col = trajeto.colunas(*trajeto.no_instante([(a, b, rumo)], t), postes)
        for i, c in enumerate(col):
            if np.isfinite(c) and i not in apagados:
                x = int(c * 400)
                img[30:34, max(0, x - 2) : x + 2] = 255
        quadros.append((t, img))
    return quadros, pontos, postes


def _situacoes(*cena):
    return [trajeto.situacao(v, a) for v, a in zip(*trajeto.avaliar(*cena))]


def test_tudo_aceso_nao_gera_suspeita():
    assert "suspeito" not in _situacoes(*_cena(set()))


def test_sequencia_apagada_vira_suspeita():
    s = _situacoes(*_cena({2, 3, 4, 5, 6}))
    assert s[4] == "suspeito" and s[0] != "suspeito"


def test_posicao_ruim_ou_poucos_quadros_nao_dao_opiniao():
    quadros, pontos, postes = _cena(set(range(8)))
    ruins = [{**p, "precisao": 40} for p in pontos]
    assert set(_situacoes(quadros, ruins, postes)) == {"sem visão"}
    assert set(_situacoes(quadros[:3], pontos, postes)) == {"sem visão"}


def test_coluna_do_poste():
    direita = np.array([[LAT + 30 * GRAU, LON + 6 * GRAU]])
    frente = np.array([[LAT + 30 * GRAU, LON]])
    atras = np.array([[LAT - 30 * GRAU, LON]])
    assert abs(trajeto.colunas(LAT, LON, 0, frente)[0] - 0.5) < 1e-6
    assert trajeto.colunas(LAT, LON, 0, direita)[0] > 0.6
    assert np.isnan(trajeto.colunas(LAT, LON, 0, atras)[0])
