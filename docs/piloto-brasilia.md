# Piloto em Brasília: viabilidade do monitoramento diário

Medições de dezembro de 2026, com imagens reais da seca de 2025 (junho a setembro).

## Conclusão

O monitoramento diário é viável para **quadras, vias ou circuitos apagados**. Não é viável para **uma lâmpada isolada** com os satélites gratuitos diários.

## O que foi medido

Foram 161 passagens dos satélites Suomi NPP (junho a setembro) e NOAA-20 (julho e agosto) sobre o Distrito Federal.

| Medida                                                            | Resultado                    |
| ----------------------------------------------------------------- | ---------------------------- |
| Noites com 90% ou mais do DF sem nuvem                            | 77 de 114 com passagem (68%) |
| Lâmpadas ativas por pixel iluminado (mediana)                     | 41                           |
| Participação máxima de uma lâmpada no brilho do pixel             | cerca de 2,4% (1 em 41)      |
| Oscilação do brilho de uma noite para outra, sem indício de falha | cerca de 23%                 |
| Oscilação comparando 10 passagens limpas com as 10 anteriores     | cerca de 11,5%               |

A participação de 2,4% supõe que toda a luz do pixel venha dos postes. Como há também comércio, casas e veículos, o valor real é menor.

## Falsos positivos e falsos negativos

Comparação de 10 passagens limpas com as 10 anteriores:

| Corte de queda | Pixels com alarme sem falha conhecida |
| -------------- | ------------------------------------- |
| 20%            | 4,95%                                 |
| 30%            | 1,37%                                 |
| 40%            | 0,40%                                 |
| 50%            | 0,11%                                 |

Com o corte de 30%, a proporção de quedas detectadas foi:

| Queda real no pixel       | Detectada           |
| ------------------------- | ------------------- |
| 2% (cerca de uma lâmpada) | 2% (igual ao acaso) |
| 20%                       | 13%                 |
| 30%                       | 50%                 |
| 40%                       | 89%                 |
| 50%                       | 98%                 |

As quedas reais foram simuladas sobre os dados medidos. Algumas "falsas" podem ser mudanças reais: só o histórico de ocorrências da CEB IPES permite separar.

As passagens foram normalizadas pelo brilho geral da cidade e realinhadas. Sem o realinhamento, a oscilação noturna sobe de 23% para 32%.

## Satélites

| Fonte                          | Detalhe                             | Frequência                    | Acesso                                                         | Serve para                                       |
| ------------------------------ | ----------------------------------- | ----------------------------- | -------------------------------------------------------------- | ------------------------------------------------ |
| VIIRS, NOAA-20 e NOAA-21       | cerca de 750 m                      | toda noite, por volta de 1h30 | gratuito, sem login; no teste, cerca de 40 min após a passagem | alerta diário por área                           |
| Black Marble (NASA)            | cerca de 500 m                      | diária                        | gratuito, com cadastro                                         | alerta diário, já corrigido para lua e atmosfera |
| SDGSAT-1 (China)               | 10 m em pancromático, 40 m em cores | não diária                    | descrito como gratuito; cadastro a confirmar                   | localizar a via ou o quarteirão                  |
| Jilin-1 (China)                | menos de 1 m                        | sob encomenda                 | comercial                                                      | ver pontos de luz individuais                    |
| CBERS-4A e Amazonia-1 (Brasil) | 2 m ou mais                         | dias                          | gratuito, INPE                                                 | imagens diurnas: árvores e obras, não luz        |

Nenhum deles é "tempo real" no sentido de vídeo contínuo: o melhor caso gratuito é uma ou duas imagens por satélite por noite.

## Postes

A BDGD da Neoenergia Brasília (ANEEL, posição de 31/12/2025) traz 309.503 pontos de iluminação pública, dos quais 266.359 ativos, praticamente todos ligados a um poste com coordenadas. O Geoportal do DF não respondeu a partir do ambiente de teste, então pode haver outra camada lá.

## Desenho proposto

1. Toda noite, baixar NOAA-20 e NOAA-21, descartar nuvens e alinhar a imagem.
2. Comparar as últimas passagens limpas de cada pixel com o seu histórico, descontando a variação da cidade.
3. Queda forte (50% ou mais) gera alerta em poucas noites; queda de 30% exige cerca de 10 passagens.
4. O alerta lista os postes do pixel. Relatos de moradores ou uma ronda confirmam qual falhou.
5. O chamado segue para a CEB IPES depois da confirmação.
