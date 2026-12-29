# Fiscaliza Luz

Analisa o brilho noturno de um município ou de uma área desenhada, compara meses, aponta locais com queda relevante e abre chamados de inspeção com os postes cadastrados na área.

O que já foi feito e o que falta: [roadmap](docs/roadmap.md). Quer ajudar? Veja o [guia para quem vai ajudar](docs/para-quem-ajuda.md).

## Como rodar

Requer Python 3.11 ou mais novo.

```bash
git clone https://github.com/edufroesbr/fiscaliza-luz.git
cd fiscaliza-luz
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app
```

Abra <http://127.0.0.1:8000>. Para os testes: `pip install -r requirements-dev.txt && python -m pytest`.

A aplicação não tem login. Não a exponha na internet sem colocar autenticação na frente.

## Uso

1. **Análise:** escolha o município, o mês, o mês de comparação e a queda considerada relevante.
2. **Chamados → Importar postes:** CSV com `codigo`, `latitude` e `longitude` (graus decimais, WGS 84) ou GeoJSON de pontos. Reimportar atualiza pelo código.
3. **Análise → Abrir chamados:** cria um chamado por área com queda, com os postes dentro dela. Áreas com chamado em andamento não se repetem.
4. **Clique em um poste** (mapa aproximado) para abrir chamado de um poste só: lâmpada apagada, árvore ou dano.
5. **Chamados → Verificar as últimas noites** roda o alerta diário para o município escolhido.
6. **E-mail** abre a mensagem pronta no seu programa de e-mail. Nada é enviado sem você confirmar.

### Alerta diário

Compara as últimas noites limpas dos satélites NOAA-20 e NOAA-21 com os 90 dias anteriores e abre chamados com o status `a confirmar`. Depois de confirmar o problema no local, mude para `aberto` e envie à concessionária.

```bash
python -m app.diario 5300108             # Brasília; use o código IBGE do município
python -m app.diario 5300108 --simular   # mostra os alertas sem abrir chamados
```

A primeira execução lê 90 noites e baixa cerca de 3,5 GB no caso de Brasília. Depois, são cerca de 40 MB por dia. Para rodar todo dia às 8h07 no Linux ou no macOS, inclua no `crontab -e`:

```
7 8 * * * cd /caminho/fiscaliza-luz && .venv/bin/python -m app.diario 5300108 >> .dados/diario.log 2>&1
```

O computador precisa estar ligado nesse horário. Uma noite perdida é recuperada na execução seguinte. O alerta indica uma área de cerca de 460 m, não o poste. Importe os postes antes: quedas em locais sem poste cadastrado são ignoradas.

### Ronda no celular

Página em [`docs/ronda`](docs/ronda) para achar o poste exato: mostra os postes da base da ANEEL ao redor da sua posição (204 mil no DF, mas incompleta no Plano Piloto: ver [piloto](docs/piloto-brasilia.md)), registra o problema com um toque, aceita marcar postes que não estão na base e gera o texto para o Ilumina DF. Também lista as áreas que perderam brilho no satélite. Os registros ficam só no aparelho.

No ar em <https://www.lexflow.tec.br/fiscaliza-luz/> depois da instalação descrita em [`implantacao`](implantacao/README.md). Rodando na sua máquina: `/ronda/`. Para refazer os postes: `python -m app.exportar_ronda`.

### Referência da estação seca

Brasília já vem com uma referência de brilho feita com 201 passagens da seca de 2026. Ela revela quedas menores ou anteriores aos 90 dias, que entram na lista de vistoria da ronda, sem abrir chamado. Para outro município, ou para refazer a cada ano:

```bash
python -m app.referencia 5300108 --inicio 2026-06-01 --fim 2026-09-24
```

### Alerta automático no GitHub

O fluxo [`alerta-diario.yml`](.github/workflows/alerta-diario.yml) roda todo dia por volta das 8h07 (horário de Brasília), sem depender do seu computador. Cada área com queda vira uma [issue](https://github.com/edufroesbr/fiscaliza-luz/issues?q=label%3Aalerta-satelite) com:

- foto aérea nítida, com a área e os postes marcados;
- brilho noturno antes e depois;
- texto pronto para colar no Ilumina DF.

São no máximo 5 issues novas por dia. Uma área com issue aberta não gera outra; as imagens dela são atualizadas enquanto a queda continuar. Depois de fechada, ela volta a ser vigiada em 30 dias (**concluída**) ou 90 dias (**não planejada**, quando não havia falha). As imagens ficam no ramo `alertas`.

Para rodar na hora: **Actions → Alerta diário → Run workflow**. Para ver os arquivos sem publicar:

```bash
python -m app.publicar 5300108 --simular pasta
```

O registro no Ilumina DF é feito por você, no app ou no [portal](https://brasilia.cidadeiluminada.com.br). Os termos de uso do sistema proíbem engenharia reversa, e não há API pública. O [pedido à CEB IPES](docs/pedido-ceb-ipes.md) solicita a autorização para integrar.

O GitHub desliga fluxos agendados de repositórios públicos após 60 dias sem atividade. Se isso ocorrer, reative na aba Actions.

### Piloto em Brasília

A ANEEL publica a base geográfica da distribuidora (BDGD), que inclui os pontos de iluminação pública do Distrito Federal. Este comando baixa e importa os postes, com número de lâmpadas e potência (posição de 31/12/2025):

```bash
python -m app.importar_bdgd --brasilia
```

Serve para outras cidades: baixe a base da distribuidora em [dadosabertos-aneel.opendata.arcgis.com](https://dadosabertos-aneel.opendata.arcgis.com/search?tags=distribuicao) e passe o arquivo no lugar de `--brasilia`. A base é da distribuidora de energia, não da CEB IPES: a situação das lâmpadas pode estar desatualizada.

O estudo de viabilidade do monitoramento diário está em [docs/piloto-brasilia.md](docs/piloto-brasilia.md), e o pedido de dados à concessionária, em [docs/pedido-ceb-ipes.md](docs/pedido-ceb-ipes.md).

Postes e chamados ficam em `.dados/iluminacao.db` (SQLite; mude com `ILUMINACAO_DB`).

## Limites dos dados

- **Resolução de cerca de 460 m.** O satélite não enxerga um poste. Ele indica uma área, que pode ter dezenas ou centenas de postes. Uma lâmpada queimada ou uma árvore sobre um poste normalmente não altera o valor medido.
- **Atraso.** O acervo mensal, usado na aba Análise, termina em junho de 2025. Para falhas recentes, use o alerta diário.
- **Toda a luz conta**, não só a pública: comércio, indústria, veículos, queimadas.
- **LED:** o sensor quase não vê luz azul. A troca de sódio por LED pode parecer queda.
- **Critério de queda:** pixel com pelo menos 5 nW/cm²/sr antes, 3 ou mais noites sem nuvem nos dois meses e queda acima do limite escolhido, descontada a queda geral da região. Os limites são convenções deste projeto.
- Os limites municipais são de uma base antiga: 7 municípios recentes não constam e ilhas podem faltar.

## Fontes

- Radiância: composições mensais VIIRS DNB (NOAA/Earth Observation Group), acervo [Light Every Night](https://registry.opendata.aws/wb-light-every-night/), do Banco Mundial.
- Imagens diárias e máscara de nuvens: VIIRS dos satélites [NOAA-20 e NOAA-21](https://registry.opendata.aws/noaa-jpss/), NOAA.
- Foto aérea: [World Imagery](https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9), Esri, Vantor e Earthstar Geographics. Reserva: contém dados modificados do [Copernicus Sentinel-2](https://registry.opendata.aws/sentinel-2-l2a-cogs/).
- Municípios: [kelvins/municipios-brasileiros](https://github.com/kelvins/municipios-brasileiros). Limites: [tbrugz/geodata-br](https://github.com/tbrugz/geodata-br).
- Mapa de ruas: OpenStreetMap.
