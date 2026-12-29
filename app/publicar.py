"""Alerta diário no GitHub: cada local com queda vira uma issue, com fotos e texto para o chamado.

Uso: python -m app.publicar 5300108 --simular pasta   (gera os arquivos sem publicar)
     python -m app.publicar 5300108                   (publica; roda no GitHub Actions)
"""

import argparse
import base64
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from . import chamados, diario, fontes, imagens

POUCAS_LAMPADAS = 10  # abaixo disso, a luz da área deve vir sobretudo de outras fontes
ETIQUETA = "alerta-satelite"
RAMO = "alertas"  # guarda só as imagens
MAXIMO = 5  # issues novas por dia
# Depois de encerrada, a mesma área só volta a gerar alerta passado este prazo, em dias.
ESPERA = {"completed": 30, "not_planned": 90}
PORTAIS = {"5300108": ("Ilumina DF", "https://brasilia.cidadeiluminada.com.br")}


class GitHub:
    def __init__(self, repositorio: str, token: str):
        self.repositorio = repositorio
        self.base = f"{os.environ.get('GITHUB_API_URL', 'https://api.github.com')}/repos/{repositorio}"
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})

    def _pedir(self, metodo: str, caminho: str, aceitar=(), **k):
        r = self.s.request(metodo, self.base + caminho, timeout=60, **k)
        if r.status_code not in aceitar:
            r.raise_for_status()
        return r

    def issues(self) -> list[dict]:
        todas, pagina = [], 1
        while True:
            parametros = {"labels": ETIQUETA, "state": "all", "per_page": 100, "page": pagina}
            lote = self._pedir("GET", "/issues", params=parametros).json()
            todas += lote
            if len(lote) < 100:
                return todas
            pagina += 1

    def guardar(self, caminho: str, arquivo: Path) -> str:
        """Envia a imagem ao ramo de imagens e devolve o endereço dela."""
        if self._pedir("GET", f"/git/ref/heads/{RAMO}", aceitar=(404,)).status_code == 404:
            principal = self._pedir("GET", "").json()["default_branch"]
            sha = self._pedir("GET", f"/git/ref/heads/{principal}").json()["object"]["sha"]
            self._pedir("POST", "/git/refs", json={"ref": f"refs/heads/{RAMO}", "sha": sha})
        corpo = {
            "message": f"Add {caminho}",
            "content": base64.b64encode(arquivo.read_bytes()).decode(),
            "branch": RAMO,
        }
        atual = self._pedir("GET", f"/contents/{caminho}", aceitar=(404,), params={"ref": RAMO})
        if atual.status_code == 200:
            corpo["sha"] = atual.json()["sha"]
        self._pedir("PUT", f"/contents/{caminho}", json=corpo)
        return f"https://github.com/{self.repositorio}/blob/{RAMO}/{caminho}?raw=true"

    def abrir(self, titulo: str, corpo: str) -> str:
        dados = {"title": titulo, "body": corpo, "labels": [ETIQUETA]}
        return self._pedir("POST", "/issues", json=dados).json()["html_url"]


def pixels_em_andamento(issues: list[dict], agora: datetime) -> set[str]:
    """Áreas que já têm issue aberta ou encerrada há pouco."""
    ocupados = set()
    for i in issues:
        if i["state"] == "closed":
            espera = ESPERA.get(i.get("state_reason") or "completed", 30)
            if agora - datetime.fromisoformat(i["closed_at"]) > timedelta(days=espera):
                continue
        m = re.search(r"<!-- pixels: ([\d,; ]+) -->", i.get("body") or "")
        if m:
            ocupados |= set(m[1].split("; "))
    return ocupados


def imagens_da_issue(corpo: str | None) -> list[str]:
    """Caminhos das imagens da issue no ramo de imagens: [postes, brilho]."""
    return re.findall(rf"/blob/{RAMO}/(imagens/[\w.-]+)\?raw=true", corpo or "")


def _desenhar(queda: dict, postes: list[dict], arquivos: list[Path], mapas: tuple):
    j, antes, depois = mapas
    imagens.mapa_dos_postes(
        arquivos[0],
        queda["pixels"],
        [(x["lat"], x["lon"]) for x in postes],
        [(x["lat"], x["lon"]) for x in _postes(_vizinhos(queda["pixels"]))],
    )
    imagens.antes_e_depois(arquivos[1], queda["pixels"], antes, depois, j, queda["queda_pct"])


def _postes(pixels: list[str]) -> list[dict]:
    marcas = ",".join("?" * len(pixels))
    with chamados.conectar() as con:
        return [
            dict(p)
            for p in con.execute(f"SELECT codigo, lat, lon, lampadas FROM postes WHERE pixel IN ({marcas})", pixels)
        ]


def _lampadas(queda: dict) -> int:
    return sum(p["lampadas"] or 1 for p in _postes(queda["pixels"]))


def areas_para_vistoria(quedas: list[dict], observar: list[dict]) -> list[dict]:
    """Lista para a ronda no celular: uma entrada por área com luz pública, sem repetir pixels."""
    saida, vistos = [], set()
    for q in quedas + observar:
        lampadas = _lampadas(q)
        poucas = lampadas < POUCAS_LAMPADAS
        if (poucas and not q.get("incompleto")) or vistos & set(q["pixels"]):
            continue
        vistos |= set(q["pixels"])
        saida.append(
            {
                "quadros": [[round(x, 5) for x in imagens.area([p], 0)] for p in q["pixels"]],
                "queda_pct": round(q["queda_pct"]),
                "lampadas": lampadas,
                "incompleto": poucas,
                "recente": q.get("persistente") is False,
            }
        )
    return saida


def _vizinhos(pixels: list[str]) -> list[str]:
    perto = set()
    for p in pixels:
        linha, coluna = map(int, p.split(","))
        perto |= {f"{linha + a},{coluna + b}" for a in (-1, 0, 1) for b in (-1, 0, 1)}
    return sorted(perto - set(pixels))


def texto_do_chamado(queda: dict, postes: list[dict], ate: datetime) -> str:
    lampadas = sum(p["lampadas"] or 1 for p in postes)
    n = len(queda["pixels"])
    tamanho = "cerca de 460 m de lado" if n == 1 else f"{n} quadros vizinhos de cerca de 460 m"
    base = "à última estação seca" if queda.get("persistente") else "aos três meses anteriores"
    return (
        "Solicito vistoria da iluminação pública nesta área. "
        f"Imagens noturnas de satélite (NOAA) até {ate:%d/%m/%Y} mostram queda de cerca de "
        f"{queda['queda_pct']:.0f}% no brilho em relação {base}. "
        f"Centro da área: {queda['lat']:.5f}, {queda['lon']:.5f} ({tamanho}). "
        + (f"Há {len(postes)} postes ({lampadas} lâmpadas) no trecho, marcados na imagem anexa. " if postes else "")
        + "Verificar lâmpadas apagadas, falta de energia no circuito e árvores encobrindo a luz."
    )


def corpo_da_issue(codigo: str, queda: dict, postes: list[dict], ate: datetime, enderecos: list[str]) -> str:
    lat, lon = f"{queda['lat']:.5f}", f"{queda['lon']:.5f}"
    nome, portal = PORTAIS.get(codigo, ("canal da concessionária", ""))
    canal = f"[{nome}]({portal})" if portal else nome
    lampadas = sum(p["lampadas"] or 1 for p in postes)
    aviso = ""
    suspeitos = f"um ou mais dos {len(postes)} postes marcados" if postes else "um ou mais postes da área"
    if lampadas < POUCAS_LAMPADAS and queda.get("incompleto"):
        aviso = (
            "\n**Atenção:** a base da ANEEL não mostra todos os postes desta região, então pode haver postes que "
            "não aparecem na imagem.\n"
        )
    elif lampadas < POUCAS_LAMPADAS:
        aviso = (
            f"\n**Atenção:** há só {lampadas} lâmpadas públicas aqui. A queda pode vir de iluminação particular "
            "(obra, comércio, propriedade). Confirme no local antes de registrar.\n"
        )
    return f"""**Suspeita, ainda não confirmada.** O satélite enxerga a área, não cada poste: {suspeitos} podem estar apagados.
{aviso}
[Abrir o local no mapa](https://www.google.com/maps/search/?api=1&query={lat},{lon})

![Foto de satélite com a área e os postes a vistoriar]({enderecos[0]})

![Brilho noturno antes e depois]({enderecos[1]})

### O que fazer

1. [ ] Passar no local à noite e identificar os postes apagados.
2. [ ] Abrir o {canal} → **Plaqueta** e escolher no mapa o poste apagado.
3. [ ] Colar o texto abaixo, ajustando para o que você viu, e anexar as duas imagens.
4. [ ] Anotar o protocolo aqui, em um comentário.

```text
{texto_do_chamado(queda, postes, ate)}
```

**Limite do satélite:** luz sob viaduto, em túnel ou passagem subterrânea, sob marquise ou copa fechada pode não aparecer na medição. Confira também esses pontos ao passar pela área.

Ao terminar, feche como **concluída** se a falha existia. Se não havia falha, feche como **não planejada**.

<!-- pixels: {"; ".join(queda["pixels"])} -->
"""


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("codigo", help="código IBGE do município, com 7 dígitos")
    p.add_argument("--simular", metavar="PASTA", type=Path, help="grava os arquivos na pasta, sem publicar")
    args = p.parse_args()
    m = next((m for m in fontes.municipios() if m["id"] == args.codigo), None)
    if m is None:
        p.error("município não encontrado")

    r = diario.executar(args.codigo, f"{m['nome']} - {m['uf']}", abrir=False)
    for erro in r["erros"][:5]:
        print("Falha:", erro)
    print(f"Passagens aproveitadas: {r['passagens_uteis']}. Última: {r['ultima_util']} (UTC).")
    print(f"Locais com queda: {r['locais']}. Ignorados por não terem poste: {r['sem_poste']}.")
    if len(r["erros"]) > diario.DIAS:
        sys.exit("Mais da metade das noites falhou: verifique o acesso aos dados da NOAA.")
    if not r["ultima_util"]:
        return

    github = None if args.simular else GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
    issues = github.issues() if github else []
    ocupados = pixels_em_andamento(issues, datetime.now(timezone.utc))
    novas = [q for q in r["quedas"] if not ocupados & set(q["pixels"])]
    # Queda só contra a estação seca é indício fraco: vai para a lista de vistoria, sem issue.
    novas = [q for q in novas if not q["persistente"]]
    print(f"Novos: {len(novas)}. Em andamento ou só na lista de vistoria: {len(r['quedas']) - len(novas)}.")

    pasta = args.simular or diario.pasta(args.codigo).parent / "imagens"
    pasta.mkdir(parents=True, exist_ok=True)
    ate = datetime.fromisoformat(r["ultima_util"])
    lista = pasta / "areas.json"
    areas = areas_para_vistoria(r["quedas"], r["observar"])
    lista.write_text(json.dumps({"ate": r["ultima_util"], "areas": areas}))
    print(f"Áreas para vistoria: {len(areas)}.")
    if github:
        github.guardar("areas.json", lista)
    # Issues abertas cuja queda continua: refaz as imagens com as noites mais recentes.
    for i in issues:
        caminhos = imagens_da_issue(i["body"]) if i["state"] == "open" else []
        area = pixels_em_andamento([i], datetime.now(timezone.utc))
        queda = next((q for q in r["quedas"] if area & set(q["pixels"])), None)
        if queda and len(caminhos) == 2:
            arquivos = [pasta / Path(c).name for c in caminhos]
            _desenhar(queda, _postes(queda["pixels"]), arquivos, r["mapas"])
            for caminho, arquivo in zip(caminhos, arquivos):
                github.guardar(caminho, arquivo)
    for q in novas[:MAXIMO]:
        nome = f"{ate:%Y-%m-%d}_{q['pixels'][0].replace(',', '-')}"
        postes = _postes(q["pixels"])
        arquivos = [pasta / f"{nome}_postes.jpg", pasta / f"{nome}_brilho.jpg"]
        _desenhar(q, postes, arquivos, r["mapas"])
        titulo = f"Queda de {q['queda_pct']:.0f}% no brilho em {q['lat']:.4f}, {q['lon']:.4f}"
        if github:
            enderecos = [github.guardar(f"imagens/{a.name}", a) for a in arquivos]
            print(github.abrir(titulo, corpo_da_issue(args.codigo, q, postes, ate, enderecos)))
        else:
            corpo = corpo_da_issue(args.codigo, q, postes, ate, [a.name for a in arquivos])
            (pasta / f"{nome}.md").write_text(f"# {titulo}\n\n{corpo}", encoding="utf-8")
            print(pasta / f"{nome}.md")


if __name__ == "__main__":
    main()
