"""Alerta diário: compara as últimas noites limpas com o histórico recente de cada local.

Uso: python -m app.diario 5300108              (código IBGE; 5300108 é Brasília)
     python -m app.diario 5300108 --simular    (mostra os alertas sem abrir chamados)
"""

import argparse
import json
import multiprocessing
import os
import re
import threading
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from . import alinhar, analise, chamados, fontes, noaa

# A NOAA mantém a máscara de nuvens por cerca de 90 dias.
DIAS = 90
PROCESSOS = int(os.environ.get("ILUMINACAO_PROCESSOS", 8))  # leituras ao mesmo tempo
COBERTURA_MIN = 0.2  # fração da região sem nuvem para aproveitar a passagem
MIN_HISTORICO = 8

# (passagens limpas recentes, queda mínima em %). Ver docs/piloto-brasilia.md.
REGRAS = ((3, 50), (5, 30))

# Queda persistente, contra a referência da estação seca (ver app/referencia.py).
PERSISTENTE = (20, 25)  # passagens limpas recentes, queda mínima em %
CONFIRMAR = 5  # e cada satélite, sozinho, precisa mostrar ao menos esta queda, em %
OBSERVAR = 10  # queda mínima, em %, em relação aos vizinhos para a área entrar na lista de vistoria
# Onde a base da ANEEL soma as lâmpadas em poucos pontos: (oeste, sul, leste, norte).
# Ali, não haver poste cadastrado não quer dizer que não haja luz pública. Ver docs/piloto-brasilia.md.
CADASTRO_INCOMPLETO = {"5300108": (-47.94, -15.84, -47.845, -15.73)}  # Plano Piloto
REFERENCIAS = Path(__file__).resolve().parent / "referencias"


def pasta(codigo: str) -> Path:
    return chamados.BANCO.parent / "diario" / codigo


def _regiao(codigo: str) -> tuple[fontes.Janela, np.ndarray]:
    geometria = fontes.limite(codigo)
    if geometria is None:
        raise fontes.RegiaoInvalida("Não há limite cadastrado para este município.")
    j = analise.janela_da_geometria(geometria)
    return j, analise.mascara(geometria, j)


# ---------- Coleta ----------


def _coletar(satelite: str, noite: date, j: fontes.Janela, destino: Path) -> str | None:
    """Grava as passagens de uma noite. Devolve a mensagem de erro, se houver."""
    try:
        passagens, completo = noaa.passagens_da_noite(satelite, noite, j)
    except (fontes.ErroFonte, OSError, KeyError) as e:
        return f"{satelite} {noite}: {e}"
    for p in passagens:
        np.savez_compressed(destino / f"{p.inicio:%Y%m%dT%H%M%S}_{satelite}.npz", radiancia=p.radiancia)
    # Noite recente sem dados pode só não ter sido publicada: tenta de novo depois.
    if completo and (passagens or noite < datetime.now(timezone.utc).date() - timedelta(days=2)):
        (destino / f"{noite}_{satelite}.ok").touch()
    return None


def atualizar(codigo: str, dias: int = DIAS, avisar=lambda feitas, total: None) -> list[str]:
    """Baixa as noites que faltam e descarta as mais antigas que o período."""
    j, _ = _regiao(codigo)
    destino = pasta(codigo)
    destino.mkdir(parents=True, exist_ok=True)
    hoje = datetime.now(timezone.utc).date()
    for arquivo in destino.iterdir():
        m = re.match(r"(\d{4})-?(\d{2})-?(\d{2})", arquivo.name)
        if m and date(*map(int, m.groups())) < hoje - timedelta(days=dias + 1):
            arquivo.unlink()
    tarefas = [
        (s, hoje - timedelta(days=n), j, destino)
        for n in range(dias)
        for s in noaa.SATELITES
        if not (destino / f"{hoje - timedelta(days=n)}_{s}.ok").exists()
    ]
    erros = []
    # Processos, não threads: a biblioteca HDF5 só lê um arquivo por vez em cada processo.
    contexto = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(min(PROCESSOS, len(tarefas) or 1), mp_context=contexto) as grupo:
        for n, erro in enumerate(grupo.map(_coletar, *zip(*tarefas)) if tarefas else [], 1):
            avisar(n, len(tarefas))
            if erro:
                erros.append(erro)
    return erros


# ---------- Detecção ----------


def carregar(codigo: str, dentro: np.ndarray) -> tuple[list[datetime], np.ndarray, list[str]]:
    datas, camadas, satelites = [], [], []
    for arquivo in sorted(pasta(codigo).glob("*T*.npz")):
        with np.load(arquivo) as z:
            rad = z["radiancia"]
        if rad.shape == dentro.shape and np.isfinite(rad[dentro]).mean() >= COBERTURA_MIN:
            datas.append(datetime.strptime(arquivo.name[:15], "%Y%m%dT%H%M%S"))
            camadas.append(rad)
            satelites.append(arquivo.name[16:19])
    return datas, np.array(camadas, "float32").reshape(-1, *dentro.shape), satelites


def _mediana(a: np.ndarray) -> np.ndarray:
    """Mediana por coluna ignorando NaN; NaN onde não há valor."""
    saida = np.full(a.shape[1], np.nan)
    tem = np.isfinite(a).any(0)
    if tem.any():
        saida[tem] = np.nanmedian(a[:, tem], axis=0)
    return saida


def carregar_referencia(codigo: str, forma: tuple[int, int]) -> np.ndarray | None:
    arquivo = REFERENCIAS / f"{codigo}.npz"
    if not arquivo.exists():
        return None
    with np.load(arquivo) as z:
        rad = z["radiancia"]
    return rad if rad.shape == forma else None


def detectar(
    camadas: np.ndarray, dentro: np.ndarray, regras=REGRAS, referencia: np.ndarray | None = None
) -> dict[str, np.ndarray]:
    """Locais cuja luz caiu nas últimas passagens limpas, em relação às anteriores.

    `camadas` vem em ordem cronológica. Cada passagem é corrigida pelo luar (fundo
    escuro da região) e pelo brilho geral da cidade naquela noite. Além da mediana,
    todas as passagens recentes precisam mostrar ao menos metade da queda mínima:
    é o que elimina a maior parte dos alarmes falsos.

    Com `referencia`, também aponta quedas menores ou mais antigas que o período lido.
    """
    forma = dentro.shape
    vazio = np.full(forma, np.nan)
    saida = {"queda": np.zeros(forma, bool), "atual": vazio.copy(), "historico": vazio.copy()}
    saida["passagens"] = np.zeros(forma, int)
    saida["persistente"] = np.zeros(forma, bool)
    if len(camadas) < MIN_HISTORICO + min(k for k, _ in regras):
        return saida
    x = camadas[:, dentro].astype("float64")
    x -= np.nanpercentile(x, 10, axis=1)[:, None]
    tipico = _mediana(x)
    iluminado = tipico >= 10
    if not iluminado.any():
        return saida
    x, tipico = x[:, iluminado], tipico[iluminado]
    fator = _mediana((x / tipico).T)
    com_fator = np.isfinite(fator) & (fator > 0)
    x = x[com_fator] / fator[com_fator, None]

    valido = np.isfinite(x)
    ordem = np.cumsum(valido[::-1], axis=0)[::-1]  # 1 = passagem limpa mais recente do pixel
    total = valido.sum(0)
    alerta = np.zeros(x.shape[1], bool)
    atual, historico, usadas = (np.full(x.shape[1], np.nan) for _ in range(3))
    for k, corte in regras:
        recentes = np.where(valido & (ordem <= k), x, np.nan)
        antes = _mediana(np.where(valido & (ordem > k), x, np.nan))
        agora = _mediana(recentes)
        maior = np.where(np.isfinite(recentes), recentes, -np.inf).max(0)
        with np.errstate(invalid="ignore"):
            novo = (
                ~alerta
                & (total >= k + MIN_HISTORICO)
                & (antes > 0)
                & (agora <= (1 - corte / 100) * antes)
                & (maior <= (1 - corte / 200) * antes)
            )
        alerta |= novo
        atual[novo], historico[novo], usadas[novo] = np.maximum(agora[novo], 0), antes[novo], k

    persistente = np.zeros_like(alerta)
    if referencia is not None:
        k, corte = PERSISTENTE
        antes = referencia[dentro][iluminado].astype("float64")
        antes[~(antes >= 10)] = np.nan
        antes *= np.nanmedian(tipico / antes) if np.isfinite(antes).any() else 1
        recentes = np.where(valido & (ordem <= k), x, np.nan)
        agora = _mediana(recentes)
        with np.errstate(invalid="ignore"):
            abaixo = (recentes < 0.9 * antes).sum(0) / np.maximum(1, np.minimum(total, k))
            persistente = ~alerta & (total >= k) & (agora <= (1 - corte / 100) * antes) & (abaixo >= 0.8)
        alerta |= persistente
        atual[persistente], historico[persistente] = np.maximum(agora[persistente], 0), antes[persistente]
        usadas[persistente] = k

    linhas, colunas = (i[iluminado] for i in np.nonzero(dentro))
    saida["persistente"][linhas[persistente], colunas[persistente]] = True
    k = regras[-1][0]
    saida["mapa_antes"], saida["mapa_depois"] = vazio.copy(), vazio.copy()
    saida["mapa_antes"][linhas, colunas] = np.where(
        np.isnan(historico), _mediana(np.where(valido & (ordem > k), x, np.nan)), historico
    )
    saida["mapa_depois"][linhas, colunas] = np.where(
        np.isnan(atual), _mediana(np.where(valido & (ordem <= k), x, np.nan)), atual
    )
    saida["queda"][linhas[alerta], colunas[alerta]] = True
    saida["atual"][linhas, colunas] = atual
    saida["historico"][linhas, colunas] = historico
    saida["passagens"][linhas[alerta], colunas[alerta]] = usadas[alerta]
    return saida


def _ultimas(r: np.ndarray, iluminado: np.ndarray, quantas: int, minimo: int) -> np.ndarray:
    """Mediana das últimas passagens válidas de cada pixel, com a cidade em 1."""
    valido = np.isfinite(r)
    ordem = np.cumsum(valido[::-1], axis=0)[::-1]
    m = _mediana(np.where(valido & (ordem <= quantas), r, np.nan).reshape(len(r), -1)).reshape(r.shape[1:])
    m = m / np.nanmedian(m[iluminado])
    m[~iluminado | (valido.sum(0) < minimo)] = np.nan
    return m


def em_observacao(
    codigo: str, camadas: np.ndarray, satelites: list[str], j: fontes.Janela, dentro: np.ndarray
) -> list[dict]:
    """Áreas que perderam brilho em relação aos vizinhos, da maior queda para a menor.

    Cada satélite precisa mostrar a queda sozinho, o que descarta erros de um só deles.
    É uma ordem de prioridade para vistoria, não uma detecção: há quase tantas áreas com
    aumento do mesmo tamanho (ver docs/piloto-brasilia.md).
    """
    referencia = carregar_referencia(codigo, dentro.shape)
    if referencia is None or len(set(satelites)) < 2:
        return []
    with np.load(REFERENCIAS / f"{codigo}.npz") as z:
        tipica = z["local"]
    iluminado = dentro & (referencia >= 10)
    x = camadas - np.array([np.nanpercentile(c[dentro], 10) for c in camadas])[:, None, None]
    x = x / _mediana((x / referencia)[:, iluminado].T)[:, None, None]
    razoes = alinhar.razoes(x, referencia) / tipica
    r = _ultimas(razoes, iluminado, PERSISTENTE[0], 15)
    queda = r <= 1 - OBSERVAR / 100
    nomes = np.array(satelites)
    for s in set(satelites):
        queda &= _ultimas(razoes[nomes == s], iluminado, 12, 8) <= 1 - CONFIRMAR / 100
    saida = []
    for linha, coluna in np.argwhere(queda):
        saida.append(
            {
                "pixels": [f"{j.linha + linha},{j.coluna + coluna}"],
                "lat": round(j.norte - (linha + 0.5) * fontes.RES, 5),
                "lon": round(j.oeste + (coluna + 0.5) * fontes.RES, 5),
                "queda_pct": round(float(1 - r[linha, coluna]) * 100, 1),
            }
        )
    return sorted(saida, key=lambda q: -q["queda_pct"])


def cadastro_incompleto(codigo: str, q: dict) -> bool:
    oeste, sul, leste, norte = CADASTRO_INCOMPLETO.get(codigo, (0, 0, 0, 0))
    return oeste <= q["lon"] <= leste and sul <= q["lat"] <= norte


def verificar(codigo: str, regiao: str, abrir: bool = True) -> dict:
    j, dentro = _regiao(codigo)
    datas, camadas, satelites = carregar(codigo, dentro)
    d = detectar(camadas, dentro, referencia=carregar_referencia(codigo, dentro.shape))
    quedas = analise.pontos_de_atencao(
        "perda", d["queda"], d["atual"], d["historico"], analise.areas_km2(j), j, maximo=None
    )
    linha0, coluna0 = j.linha, j.coluna
    for q in quedas:
        posicoes = [tuple(map(int, p.split(","))) for p in q["pixels"]]
        q["persistente"] = all(bool(d["persistente"][a - linha0, b - coluna0]) for a, b in posicoes)
    observar = em_observacao(codigo, camadas, satelites, j, dentro)
    for q in quedas + observar:
        q["incompleto"] = cadastro_incompleto(codigo, q)
    # Com o cadastro importado, queda onde não há poste não é da iluminação pública,
    # a não ser onde se sabe que o cadastro é incompleto.
    com_poste = chamados.pixels_com_poste(
        j.oeste, j.norte - j.altura * fontes.RES, j.oeste + j.largura * fontes.RES, j.norte
    )
    todas = len(quedas)
    if com_poste:
        quedas = [q for q in quedas if q["incompleto"] or com_poste & set(q["pixels"])]
    resultado = {
        "passagens_uteis": len(datas),
        "ultima_util": datas[-1].isoformat() if datas else None,
        "suficiente": len(datas) >= MIN_HISTORICO + REGRAS[0][0],
        "locais": len(quedas),
        "sem_poste": todas - len(quedas),
        "quedas": quedas,
        "observar": observar,
        "mapas": (j, d.get("mapa_antes"), d.get("mapa_depois")),
    }
    # Queda só contra a estação seca é indício fraco: entra na lista de vistoria, sem chamado.
    recentes = [q for q in quedas if not q["persistente"]]
    if abrir and recentes:
        resultado |= chamados.abrir_por_satelite(
            regiao,
            {"tipo": "diario", "ate": f"{datas[-1]:%Y-%m-%d}"},
            recentes,
            status="a confirmar",
        )
    return resultado


# ---------- Execução pelo servidor ----------

_trava = threading.Lock()
_execucoes: dict[str, dict] = {}


def situacao(codigo: str) -> dict:
    with _trava:
        if codigo in _execucoes:
            return dict(_execucoes[codigo])
    arquivo = pasta(codigo) / "resultado.json"
    return json.loads(arquivo.read_text()) if arquivo.exists() else {"estado": "nunca"}


def executar(codigo: str, regiao: str, dias: int = DIAS, abrir: bool = True, avisar=lambda f, t: None) -> dict:
    erros = atualizar(codigo, dias, avisar)
    r = verificar(codigo, regiao, abrir)
    detalhes = {"quedas": r.pop("quedas"), "mapas": r.pop("mapas"), "observar": r.pop("observar")}
    r |= {
        "estado": "pronto",
        "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "noites_com_erro": len(erros),
    }
    (pasta(codigo) / "resultado.json").write_text(json.dumps(r))
    return r | detalhes | {"erros": erros}


def iniciar(codigo: str, regiao: str) -> dict:
    """Dispara a verificação em segundo plano; não duplica se já houver uma em curso."""
    with _trava:
        if _execucoes.get(codigo, {}).get("estado") == "executando":
            return dict(_execucoes[codigo])
        _execucoes[codigo] = {"estado": "executando", "feitas": 0, "total": 0}

    def avisar(feitas, total):
        with _trava:
            _execucoes[codigo] = {"estado": "executando", "feitas": feitas, "total": total}

    def tarefa():
        try:
            executar(codigo, regiao, avisar=avisar)
            with _trava:
                _execucoes.pop(codigo)
        except Exception as e:
            with _trava:
                _execucoes[codigo] = {"estado": "erro", "mensagem": str(e)}

    threading.Thread(target=tarefa, daemon=True).start()
    return situacao(codigo)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("codigo", help="código IBGE do município, com 7 dígitos")
    p.add_argument("--simular", action="store_true", help="não abre chamados")
    args = p.parse_args()
    m = next((m for m in fontes.municipios() if m["id"] == args.codigo), None)
    if m is None:
        p.error("município não encontrado")
    r = executar(
        args.codigo,
        f"{m['nome']} - {m['uf']}",
        abrir=not args.simular,
        avisar=lambda f, t: print(f"\rNoites lidas: {f} de {t}", end="", flush=True),
    )
    print()
    for erro in r["erros"][:5]:
        print("Falha:", erro)
    print(f"Passagens aproveitadas: {r['passagens_uteis']}. Última: {r['ultima_util']} (UTC).")
    if not r["suficiente"]:
        print("Ainda não há noites limpas suficientes para comparar.")
    print(f"Locais com queda: {r['locais']}. Ignorados por não terem poste: {r['sem_poste']}.")
    if "abertos" in r:
        print(f"Chamados a confirmar: {r['abertos']} novos, {r['repetidos']} já em andamento, {r['restantes']} restantes.")


if __name__ == "__main__":
    main()
