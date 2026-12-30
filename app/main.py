import base64
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import analise, chamados, diario, envios, fontes


@asynccontextmanager
async def _ciclo(_: FastAPI):
    threading.Thread(target=envios.rotina, daemon=True).start()
    yield


app = FastAPI(title="Iluminação noturna por satélite", lifespan=_ciclo)
app.include_router(envios.publico)
app.include_router(envios.painel)
leitores = ThreadPoolExecutor(max_workers=8)

MES = r"^\d{4}-(0[1-9]|1[0-2])$"


class PedidoAnalise(BaseModel):
    geometria: dict
    mes: str = Field(pattern=MES)
    comparar: str | None = Field(default=None, pattern=MES)
    queda_min: float = Field(default=30, ge=10, le=95)


class PedidoVerificacao(PedidoAnalise):
    comparar: str = Field(pattern=MES)
    regiao: str = Field(max_length=200)


class PedidoChamado(BaseModel):
    poste_id: int
    motivo: str


class PedidoStatus(BaseModel):
    status: str


class PedidoSerie(BaseModel):
    geometria: dict
    mes_do_ano: int = Field(ge=1, le=12)


@app.exception_handler(chamados.ErroCadastro)
@app.exception_handler(fontes.RegiaoInvalida)
def pedido_invalido(_: Request, e: Exception):
    return JSONResponse({"detail": str(e)}, status_code=422)


@app.exception_handler(fontes.ErroFonte)
def fonte_indisponivel(_: Request, e: Exception):
    return JSONResponse({"detail": str(e)}, status_code=502)


def _composicao(mes: str) -> fontes.Composicao:
    comp = fontes.catalogo().get(mes)
    if comp is None:
        raise HTTPException(404, f"Não há imagem disponível para {mes}.")
    return comp


def _base64(a: np.ndarray) -> str:
    return base64.b64encode(a.astype("<f4").tobytes()).decode()


@app.get("/api/municipios")
def listar_municipios():
    return fontes.municipios()


@app.get("/api/municipios/{codigo}/limite")
def limite_municipio(codigo: str):
    if not any(m["id"] == codigo for m in fontes.municipios()):
        raise HTTPException(404, "Município não encontrado.")
    geometria = fontes.limite(codigo)
    if geometria is None:
        raise HTTPException(
            404,
            "A base de limites ainda não inclui este município (criado recentemente). "
            "Desenhe a área no mapa ou importe um GeoJSON.",
        )
    return geometria


@app.get("/api/meses")
def listar_meses():
    return list(fontes.catalogo())


@app.post("/api/analise")
def analisar(p: PedidoAnalise):
    comp = _composicao(p.mes)
    comp_antes = _composicao(p.comparar) if p.comparar else None
    j = analise.janela_da_geometria(p.geometria)
    dentro = analise.mascara(p.geometria, j)
    areas = analise.areas_km2(j)

    futuro_antes = leitores.submit(fontes.ler_mes, comp_antes, j) if comp_antes else None
    rad, noites = fontes.ler_mes(comp, j)
    resumo = analise.resumir(rad, dentro, areas)
    if resumo is None:
        raise HTTPException(422, f"Nenhuma noite sem nuvens nesta região em {p.mes}. Escolha outro mês.")

    avisos = []
    poucas = 100 * areas[dentro & (noites < analise.MIN_NOITES)].sum() / areas[dentro].sum()
    if poucas > 20:
        avisos.append(
            f"{poucas:.0f}% da área teve menos de {analise.MIN_NOITES} noites sem nuvem em {p.mes}: "
            "resultado pouco confiável."
        )

    sel, entorno = analise.vazios(rad, dentro)
    pontos = analise.pontos_de_atencao("vazio", sel, rad, entorno, areas, j)
    resposta = {
        "mes": p.mes,
        "resumo": resumo | {"noites": float(np.median(noites[dentro]))},
        "faixas": analise.faixas(rad, dentro, areas),
        "grade": {
            "largura": j.largura,
            "altura": j.altura,
            "oeste": j.oeste,
            "norte": j.norte,
            "res": fontes.RES,
            "atual": _base64(np.where(dentro, rad, np.nan)),
        },
        "comparacao": None,
    }

    if comp_antes:
        antes, noites_antes = futuro_antes.result()
        # Compara só os pixels observados nos dois meses.
        comum = dentro & np.isfinite(rad) & np.isfinite(antes)
        a, b = analise.resumir(rad, comum, areas), analise.resumir(antes, comum, areas)
        if a is None:
            avisos.append(f"Sem pixels observados tanto em {p.mes} quanto em {p.comparar}: sem comparação.")
        else:
            resposta["comparacao"] = {
                "mes": p.comparar,
                "media": b["media"],
                "variacao_pct": 100 * (a["media"] / b["media"] - 1) if b["media"] > 0 else None,
                "variacao_area_km2": a["area_iluminada_km2"] - b["area_iluminada_km2"],
            }
            resposta["grade"]["antes"] = _base64(np.where(dentro, antes, np.nan))
            pontos += analise.pontos_de_atencao(
                "perda",
                analise.perdas(rad, antes, dentro, noites, noites_antes, p.queda_min),
                rad,
                antes,
                areas,
                j,
            )
            razao = analise.razao_regional(rad, antes, dentro)
            if razao < 0.85:
                avisos.append(
                    f"A região toda caiu cerca de {100 * (1 - razao):.0f}%. Só aparecem como queda os locais "
                    "que caíram além disso."
                )
            if 100 * areas[dentro & (noites_antes < analise.MIN_NOITES)].sum() / areas[dentro].sum() > 20:
                avisos.append(f"Poucas noites sem nuvem em {p.comparar}: comparação pouco confiável.")
            if comp.versao != comp_antes.versao:
                avisos.append(
                    "Os dois meses usam versões diferentes do processamento da NOAA (vcm/ecm); "
                    "parte da variação pode vir disso."
                )
            if p.mes[5:] != p.comparar[5:]:
                avisos.append("Meses do ano diferentes: a estação e a vegetação também alteram o brilho.")

    pontos.sort(key=lambda q: -q["falta"])
    resposta["pontos"] = [{k: v for k, v in q.items() if k != "pixels"} for q in pontos]
    resposta["avisos"] = avisos
    return resposta


@app.post("/api/serie")
def serie(p: PedidoSerie):
    """Mesmo mês em todos os anos disponíveis, para não misturar o efeito da estação."""
    j = analise.janela_da_geometria(p.geometria)
    dentro = analise.mascara(p.geometria, j)
    areas = analise.areas_km2(j)
    comps = [c for m, c in fontes.catalogo().items() if int(m[5:]) == p.mes_do_ano]

    def ponto(c: fontes.Composicao):
        rad, noites = fontes.ler_mes(c, j)
        r = analise.resumir(rad, dentro, areas)
        return r and {
            "mes": c.mes,
            "media": r["media"],
            "pct_iluminada": r["pct_iluminada"],
            "noites": float(np.median(noites[dentro])),
            "versao": c.versao,
        }

    return [x for x in leitores.map(ponto, comps) if x]


@app.get("/api/postes")
def listar_postes(oeste: float, sul: float, leste: float, norte: float):
    return chamados.listar_postes(oeste, sul, leste, norte, 3000)


@app.post("/api/postes")
def importar_postes(texto: str = Body(max_length=100_000_000)):
    return chamados.importar_postes(texto)


@app.get("/api/chamados")
def listar_chamados():
    return chamados.listar()


@app.get("/api/chamados.csv")
def exportar_chamados():
    return Response(
        chamados.exportar_csv(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="chamados.csv"'},
    )


@app.post("/api/chamados")
def abrir_chamado(p: PedidoChamado):
    return chamados.abrir_por_poste(p.poste_id, p.motivo)


@app.patch("/api/chamados/{chamado_id}")
def mudar_status(chamado_id: int, p: PedidoStatus):
    c = chamados.mudar_status(chamado_id, p.status)
    if c is None:
        raise HTTPException(404, "Chamado não encontrado.")
    return c


@app.post("/api/verificacoes")
def verificar(p: PedidoVerificacao):
    """Abre um chamado para cada área com queda de brilho relevante."""
    if p.comparar >= p.mes:
        raise HTTPException(422, "Para abrir chamados, compare com um mês anterior ao analisado.")
    comp, comp_antes = _composicao(p.mes), _composicao(p.comparar)
    j = analise.janela_da_geometria(p.geometria)
    dentro = analise.mascara(p.geometria, j)
    futuro_antes = leitores.submit(fontes.ler_mes, comp_antes, j)
    rad, noites = fontes.ler_mes(comp, j)
    antes, noites_antes = futuro_antes.result()
    sel = analise.perdas(rad, antes, dentro, noites, noites_antes, p.queda_min)
    quedas = analise.pontos_de_atencao("perda", sel, rad, antes, analise.areas_km2(j), j, maximo=None)
    return chamados.abrir_por_satelite(p.regiao, {"mes": p.mes, "comparado": p.comparar}, quedas)


def _municipio(codigo: str) -> dict:
    m = next((m for m in fontes.municipios() if m["id"] == codigo), None)
    if m is None:
        raise HTTPException(404, "Município não encontrado.")
    return m


@app.get("/api/diario/{codigo}")
def situacao_diario(codigo: str):
    _municipio(codigo)
    return diario.situacao(codigo)


@app.post("/api/diario/{codigo}")
def verificar_diario(codigo: str):
    """Baixa as noites que faltam e abre chamados a confirmar, em segundo plano."""
    m = _municipio(codigo)
    return diario.iniciar(codigo, f"{m['nome']} - {m['uf']}")


app.mount("/ronda", StaticFiles(directory=Path(__file__).parent.parent / "docs" / "ronda", html=True), name="ronda")
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
