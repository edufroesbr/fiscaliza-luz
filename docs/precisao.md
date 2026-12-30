# Como acertar mais

**Falso positivo** é o chamado aberto para um poste que está funcionando. **Falso negativo** é o poste apagado que ninguém apontou. O primeiro desperdiça equipe; o segundo deixa a rua no escuro.

Os números de hoje estão em [piloto-brasilia.md](piloto-brasilia.md#primeiras-falhas-vistas-em-campo-e-o-que-o-satélite-enxerga). Em resumo: o satélite atual só encontra bem perdas a partir de uns 15% da luz de um quadro de 460 m, e a lista de vistoria quase não se distingue do acaso.

## O que outros projetos fizeram

As informações vêm de resumos de busca feitos em 30/12/2026; os textos completos ainda precisam ser lidos. Nenhuma das fontes traz a taxa de alarmes falsos de um serviço em operação.

| Projeto                                                                                                                                                                                               | O que faz                                                                                                                                                                   | O que aproveitar                                             |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| [FixMyStreet Pro](https://www.mysociety.org/2018/12/19/reporting-by-numbers-with-fixmystreet-pro/), Reino Unido                                                                                       | A pessoa toca no poste exato, e o código dele vai junto no pedido                                                                                                           | Plaqueta em todo registro                                    |
| [Chicago](https://catalog.data.gov/dataset/311-service-requests-street-lights-all-out-historical), Estados Unidos                                                                                     | Junta pedidos repetidos do mesmo grupo de postes, e a equipe confere o grupo inteiro                                                                                        | Um só chamado por sequência                                  |
| [Belo Horizonte](https://prefeitura.pbh.gov.br/noticias/bh-em-pauta-luminarias-inteligentes)                                                                                                          | A luminária conectada avisa a concessionária quando não acende. A prefeitura informa que o prazo de atendimento caiu de até 10 dias para no máximo 48 horas com a concessão | Sensor é o caminho para achar poste isolado sem ronda        |
| [MIT](https://news.mit.edu/2016/drive-monitoring-urban-streetlights-0916), testes em quatro cidades                                                                                                   | Câmeras e medidor de luz em um carro procuram lâmpadas apagadas e vãos escuros                                                                                              | Ronda de carro, por exemplo em veículos que já rodam à noite |
| [TxDOT, Fort Worth](https://www.txdot.gov/about/programs/innovative-transportation/innovative-transportation-in-texas/txdots-innovation-catalog/illumination-outage-application.html), Estados Unidos | Mede a tensão a distância e confirma pela câmera antes de agir                                                                                                              | Dois indícios independentes antes do chamado                 |

## Regras do projeto

1. **Só vira chamado o que uma pessoa viu apagado à noite.** O satélite indica onde olhar; sozinho, não abre chamado.
2. **Todo chamado leva a plaqueta**, a foto e a hora.
3. **Antes de abrir, conferir se o poste já tem chamado ativo.**
4. **Cinco ou mais em sequência geram um só chamado.** A ronda avisa quando há 5 registros próximos.
5. **Toda área vistoriada tem resultado, inclusive "tudo aceso".** Sem isso, não há como medir o erro.
6. **Chamado encerrado só conta como resolvido depois de nova visita à noite.** Um defeito intermitente pode estar aceso quando a equipe chega.

## Como medir

| Medida    | Conta                                                                                    | Meta inicial                |
| --------- | ---------------------------------------------------------------------------------------- | --------------------------- |
| Precisão  | chamados com defeito confirmado pela CEB IPES ÷ chamados encerrados                      | 90% nos chamados da ronda   |
| Cobertura | postes apagados que o projeto apontou ÷ apagados achados em uma ronda completa do trecho | medir antes de fixar a meta |
| Repetidos | chamados para poste ou sequência que já tinha pedido ativo                               | zero                        |
| Tempo     | dias entre o chamado e a luz acesa, conferida no local                                   | medir antes de fixar a meta |

As metas são propostas do projeto. Com menos de 30 casos, a precisão deve ser lida como tendência, não como resultado.

## Quem não conhece o Ilumina DF

Muita falha pode ficar sem pedido porque o morador não sabe onde pedir. A ronda já leva ao portal oficial e deixa o texto pronto. Há também um [cartaz A4 com QR code](cartaz/cartaz.pdf) para condomínios, escolas e prefeituras de quadra.
