# Roadmap

Situação em **29/12/2026**. Atualize esta página sempre que um item mudar de estado.

**Onde estamos:** a ferramenta está no ar e a análise roda todo dia. O projeto tem suspeitas, mas **nenhuma falha confirmada em campo**. Os dois próximos passos que mais importam são vistoriar as áreas e receber a autorização para publicar os postes da Seduh-DF.

## Feito

- [x] Análise diária com os satélites NOAA-20 e NOAA-21, automática, às 8h07
- [x] Alertas em [Issues](https://github.com/edufroesbr/fiscaliza-luz/issues?q=label%3Aalerta-satelite), com imagens e texto pronto (8 abertos)
- [x] Referência de brilho da seca de 2026, para achar quedas menores
- [x] Lista de áreas para vistoria, só com quedas vistas pelos dois satélites (54 áreas)
- [x] 204.127 postes da base pública da ANEEL
- [x] Ronda no celular, com registro de poste fora do mapa e aviso em viadutos e passagens cobertas
- [x] Site no ar: <https://www.lexflow.tec.br/fiscaliza-luz/>
- [x] Conferência por amostra com o Ilumina DF (SEPN 505 e SQS 111)
- [x] Levantamento de postes da Seduh-DF recebido e cruzado com a ANEEL, só para análise interna
- [x] Busca de quedas antigas, com o histórico mensal de 2024 e 2025

## Aguardando resposta

| Item                                                                       | Com quem                    | Desde      | O que destrava                               |
| -------------------------------------------------------------------------- | --------------------------- | ---------- | -------------------------------------------- |
| Autorização para publicar as posições dos postes e arquivo de 2024         | Seduh-DF                    | 29/12/2026 | Cerca de 128 mil postes a mais no mapa       |
| Cadastro atual e histórico de ocorrências, pela Lei de Acesso à Informação | CEB IPES, pelo Participa DF | 29/12/2026 | Medir acertos e erros; mapa atualizado       |
| Aprovação do cadastro e dúvida sobre os termos de uso                      | SDGSAT-1 (CBAS)             | 29/12/2026 | Imagem noturna de 10 m, para localizar a rua |
| Conversa de apresentação do projeto                                        | GDF                         | 29/12/2026 | Piloto conjunto em uma região                |

## A fazer

### Agora

- [ ] **Vistoriar à noite** os alertas 1 e 2 e as áreas com maior queda, anotando também onde está tudo aceso
- [ ] Registrar o resultado em cada issue: **concluída** se havia falha, **não planejada** se não havia
- [ ] Atualizar o servidor para a versão mais recente

### Quando a Seduh-DF autorizar

- [ ] Importar os postes da Seduh-DF no alerta diário, na ronda e na imagem do servidor, com a fonte citada
- [ ] Rever a regra do Plano Piloto que aceita queda sem poste cadastrado: com esses postes, ela deixa de ser necessária
- [ ] Atualizar a lista pública de vistoria (de 54 para 63 áreas, nos dados de 29/12/2026)

### Melhorias na detecção

- [ ] Completar a referência da seca em 8 áreas do Lago Sul que ficaram sem ela
- [ ] Transformar a busca de quedas antigas em rotina do sistema
- [ ] Separar troca por LED de falha: a troca pode parecer queda para o satélite
- [ ] Recalibrar os cortes com as vistorias e com o histórico da CEB IPES
- [ ] Testar o SDGSAT-1 em duas noites limpas da mesma área
- [ ] Refazer a referência na seca de 2027

### Depois

- [ ] Piloto em uma região administrativa, com a CEB IPES e o GDF
- [ ] Registro automático de chamados, só com autorização formal da CEB IPES
- [ ] Cruzar com a base de árvores do Brasília Ambiental, para indicar copa sobre a luz
- [ ] Levar para outros municípios

## Como saber se está funcionando

Estas medidas ainda não existem. Dependem das vistorias:

| Medida                                   | Hoje               |
| ---------------------------------------- | ------------------ |
| Áreas vistoriadas                        | nenhuma registrada |
| Suspeitas confirmadas como falha         | sem dado           |
| Falhas conhecidas que o satélite não viu | sem dado           |
| Tempo entre o alerta e o reparo          | sem dado           |

Números e método: [piloto-brasilia.md](piloto-brasilia.md). Tarefas para ajudantes: [para-quem-ajuda.md](para-quem-ajuda.md).
