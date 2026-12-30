# Roadmap

Situação em **29/12/2026**. Atualize esta página sempre que um item mudar de estado.

**Onde estamos:** a ferramenta está no ar e a análise roda todo dia. A ronda já encontrou **6 postes apagados** na Asa Sul, 5 deles em sequência, todos já com chamado aberto na CEB IPES, e o satélite não viu nenhum. **Nenhuma suspeita do satélite foi confirmada em campo.** [Entenda por quê](piloto-brasilia.md#primeiras-falhas-vistas-em-campo-e-o-que-o-satélite-enxerga).

## Próximos passos, por prioridade

| Ordem | Passo                                                        | Por que vem agora                                                              | Quem faz                 |
| ----- | ------------------------------------------------------------ | ------------------------------------------------------------------------------ | ------------------------ |
| 1     | Vistoriar à noite os alertas 2 e 1 e mais 8 áreas da lista   | Sem isso, não se sabe quantas suspeitas são reais                              | Equipe do projeto        |
| 2     | Atualizar o servidor e usar o resultado da área na ronda     | Sem anotar também o "tudo aceso", não há como medir acerto e erro              | Equipe do projeto        |
| 3     | Pedir à CEB IPES a lista de plaquetas com posição            | Na SQS 311, nenhuma das 6 plaquetas consultadas tem poste nas bases do projeto | Coordenação do projeto   |
| 4     | Obter a autorização da Seduh-DF e o levantamento de 2024     | Destrava cerca de 128 mil postes no mapa                                       | Coordenação e a Seduh-DF |
| 5     | Apresentar o piloto ao GDF, já com o resultado das vistorias | Um acerto confirmado vale mais que uma lista de suspeitas                      | Coordenação do projeto   |

## Feito

- [x] Análise diária com os satélites NOAA-20 e NOAA-21, automática, às 8h07
- [x] Alertas em [Issues](https://github.com/edufroesbr/fiscaliza-luz/issues?q=label%3Aalerta-satelite), com imagens e texto pronto (8 abertos)
- [x] Referência de brilho da seca de 2026, para achar quedas menores
- [x] Lista de áreas para vistoria, só com quedas vistas pelos dois satélites (54 áreas)
- [x] 204.127 postes da base pública da ANEEL
- [x] Ronda no celular, com registro de poste fora do mapa e aviso em viadutos e passagens cobertas
- [x] Site no ar (última versão conferida no servidor: `prod-6d04051`): <https://www.lexflow.tec.br/fiscaliza-luz/>
- [x] Conferência por amostra com o Ilumina DF (SEPN 505, SQS 111 e SQS 311)
- [x] Levantamento de postes da Seduh-DF (2016 e 2023) recebido e cruzado com a ANEEL, só para análise interna
- [x] Limite da base da Seduh-DF identificado: boa junto às ruas, falha no interior das quadras (amostra pequena)
- [x] Número da plaqueta na ronda, junto ao registro e ao texto do chamado
- [x] Resultado da área na ronda ("havia luz apagada" ou "tudo aceso") e aviso de sequência com 5 ou mais postes apagados
- [x] Os 6 postes apagados da Asa Sul com chamado aberto na CEB IPES: 5 em um só pedido e 1 em outro
- [x] Regras e medidas de [precisão](precisao.md), com base em projetos semelhantes
- [x] Busca de quedas antigas, com o histórico mensal de 2024 e 2025

## Aguardando resposta

| Item                                                                                                                                      | Com quem                    | Desde      | O que destrava                                                  |
| ----------------------------------------------------------------------------------------------------------------------------------------- | --------------------------- | ---------- | --------------------------------------------------------------- |
| Autorização para publicar as posições dos postes e arquivo de 2024                                                                        | Seduh-DF                    | 29/12/2026 | Cerca de 128 mil postes a mais no mapa                          |
| Cadastro atual e histórico de ocorrências, pela Lei de Acesso à Informação                                                                | CEB IPES, pelo Participa DF | 29/12/2026 | Medir acertos e erros; mapa atualizado                          |
| Complemento: plaquetas, telegestão, rondas noturnas e autorização de uso (resposta até cerca de 18/01/2027, ou 28/01/2027 se prorrogarem) | CEB IPES, pelo Participa DF | 29/12/2026 | Ligar cada poste à plaqueta e saber onde já há aviso automático |
| Conversa de apresentação do projeto                                                                                                       | GDF                         | 29/12/2026 | Piloto conjunto em uma região                                   |

## A fazer

### Agora

- [ ] **Vistoriar à noite** os alertas 1 e 2 e as áreas com maior queda, anotando também onde está tudo aceso
- [ ] Registrar o resultado em cada issue: **concluída** se havia falha, **não planejada** se não havia
- [ ] Conferir mais 20 plaquetas à mão, contra os postes da Seduh-DF, separando ruas e interior de quadras
- [ ] Atualizar o servidor, para a ronda passar a pedir a plaqueta, avisar de sequências e guardar o resultado das áreas
- [ ] Complementar o pedido à CEB IPES com o exemplo da SQS 311

### Quando a Seduh-DF autorizar

- [ ] Importar os postes da Seduh-DF, sem tratar o interior das quadras como completo, no alerta diário, na ronda e na imagem do servidor, com a fonte citada
- [ ] Rever a regra do Plano Piloto que aceita queda sem poste cadastrado: com esses postes, ela deixa de ser necessária
- [ ] Atualizar a lista pública de vistoria (de 54 para 63 áreas, nos dados de 29/12/2026)

### Melhorias na detecção

- [ ] Completar a referência da seca em 8 áreas do Lago Sul que ficaram sem ela
- [ ] Transformar a busca de quedas antigas em rotina do sistema
- [ ] Separar troca por LED de falha: a troca pode parecer queda para o satélite
- [ ] Rever a lista de vistoria: com o corte atual, há quase tantos aumentos quanto quedas
- [ ] Recalibrar os cortes com as vistorias e com o histórico da CEB IPES
- [x] SDGSAT-1: descartado em 30/12/2026, pois a equipe não faz imagens de Brasília
- [ ] Alinhar ao mapa a foto noturna da NASA de 20/05/2025 e procurar vias sem luz
- [ ] Pedir à NASA fotos noturnas novas de Brasília
- [ ] Pedir cotação do Jilin-1 e procurar parceiro para voo noturno
- [ ] Refazer a referência na seca de 2027

### Detecção automática, sem depender do morador

Estudo e regras em [deteccao-automatica.md](deteccao-automatica.md).

- [x] Pedir à CEB IPES os dados da telegestão e das rondas noturnas previstas no contrato
- [x] Protótipo: página que grava vídeo e posição no carro e programa que compara com os postes (testado só com simulação)
- [x] [Envio de vídeo por convite](video-voluntario.md), com análise isolada e exclusão do vídeo
- [ ] Juntar imagens noturnas reais de Brasília e marcar luminárias acesas e apagadas, para treinar o detector
- [ ] Parceria com Uber e 99 para um piloto com motoristas voluntários
- [ ] Gravar a SQS 311 e a W1 em duas noites e comparar com os postes já conferidos
- [ ] Pedir à SSP-DF um aviso de "rua escura" a partir das câmeras do DF 360, sem imagens
- [ ] Conferir 59 casos sem nenhum erro (ou 93 com 1 erro) para comprovar 95% de acerto
- [ ] Autorização da CEB IPES para o envio automático

### Divulgação

- [x] [Cartaz A4 com QR code](cartaz/cartaz.pdf) que ensina a pedir o conserto pelos canais oficiais
- [ ] Distribuir o cartaz em condomínios, escolas e prefeituras de quadra

### Depois

- [ ] Piloto em uma região administrativa, com a CEB IPES e o GDF
- [ ] Cruzar com a base de árvores do Brasília Ambiental, para indicar copa sobre a luz
- [ ] Levar para outros municípios

## Objetivo final: chamado automático no Ilumina DF

Identificar o poste apagado, achar o código dele no Ilumina DF (a plaqueta) e registrar o chamado sem redigitar nada.

| Etapa                                    | Situação                                                                                       |
| ---------------------------------------- | ---------------------------------------------------------------------------------------------- |
| 1. Achar a área com suspeita             | Feito, todo dia                                                                                |
| 2. Confirmar o poste apagado no local    | Feito na ronda, por uma pessoa                                                                 |
| 3. Ligar o poste ao código do Ilumina DF | Em parte: a ronda guarda a plaqueta lida no local. O cadastro completo depende da CEB IPES     |
| 4. Montar o pedido                       | Feito: texto pronto, com local e defeito                                                       |
| 5. Enviar e receber o protocolo          | Manual. O envio automático depende de autorização e acesso técnico da CEB IPES, já solicitados |
| 6. Acompanhar até o reparo               | Falta. Depende do mesmo acesso                                                                 |

Regras: suspeita do satélite, sozinha, não abre chamado; cada poste só gera um chamado por vez; nada é enviado sem a autorização da CEB IPES, porque os termos do sistema proíbem engenharia reversa.

## Como saber se está funcionando

Estas medidas ainda não existem. Dependem das vistorias:

| Medida                                   | Hoje                      |
| ---------------------------------------- | ------------------------- |
| Áreas vistoriadas                        | nenhuma registrada        |
| Suspeitas confirmadas como falha         | sem dado                  |
| Falhas conhecidas que o satélite não viu | 6 de 6 (um só local)      |
| Tempo entre o chamado e o reparo         | contando desde 29/12/2026 |

Números e método: [piloto-brasilia.md](piloto-brasilia.md). Tarefas para ajudantes: [para-quem-ajuda.md](para-quem-ajuda.md).
