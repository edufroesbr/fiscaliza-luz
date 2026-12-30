# Piloto em Brasília: viabilidade do monitoramento diário

Medições de dezembro de 2026, com imagens reais.

## Conclusão

O monitoramento diário é viável para **quadras, vias ou circuitos apagados**. Não é viável para **uma lâmpada isolada** com os satélites gratuitos diários.

## Regra em uso no alerta diário

Calibrada com 186 passagens reais do NOAA-20 e do NOAA-21 sobre o DF, de 30/09 a 29/12/2026 (estação chuvosa). Dessas, 61 tinham pelo menos 20% do DF sem nuvem e foram usadas. Cada local teve cerca de 44 passagens limpas em 90 dias.

Um local entra em alerta quando uma destas condições ocorre, em relação às passagens limpas anteriores (no mínimo 8):

| Últimas passagens limpas | Queda na mediana | Todas elas com queda de ao menos | Alarme sem falha conhecida | Quedas de 50% detectadas | Quedas de 70% detectadas |
| ------------------------ | ---------------- | -------------------------------- | -------------------------- | ------------------------ | ------------------------ |
| 3                        | 50%              | 25%                              | 0,03% dos pixels           | 50%                      | 100%                     |
| 5                        | 30%              | 15%                              | 0,09% dos pixels           | 97%                      | 100%                     |

Uma queda real de 30% é detectada em 39% dos casos com 5 passagens. As quedas foram simuladas sobre dados reais.

Na verificação de 29/12/2026, 5 locais entraram em alerta, entre cerca de 5.150 pixels iluminados. Três não tinham poste cadastrado e são ignorados quando a base de postes está importada. Restaram 2, ainda não conferidos em campo:

| Local              | Queda | Lâmpadas no pixel |
| ------------------ | ----- | ----------------- |
| -16,0125, -48,0125 | 34%   | 89                |
| -16,0083, -48,0875 | 76%   | 4                 |

As coordenadas com correção de relevo reduziram a oscilação de uma noite para outra de 23% (estudo abaixo) para 14%.

## Queda persistente, contra a seca

Com só 90 dias de histórico, uma área apagada há mais tempo parece normal. Por isso há uma terceira regra, que compara as 20 últimas passagens limpas com a mediana da seca de 2026 (1º/06 a 24/09, cerca de 85 passagens limpas por área).

- Incerteza da referência: 4%, medida comparando duas metades independentes da seca.
- Corte: mediana 25% menor, com ao menos 80% das passagens recentes 10% abaixo da referência.
- Quedas simuladas detectadas: 18% das de 20%, 48% das de 25%, 80% das de 30%, 98% das de 40%.
- Áreas apontadas sem falha conhecida: 0,45%. Parte pode ser falha real, parte é efeito da estação (vegetação, poeira).
- **Controle:** há 16 áreas com queda de 25% ou mais e 25 com aumento equivalente. Obras novas explicam parte dos aumentos, mas o equilíbrio mostra que a regra sozinha não prova falha. Por isso ela só alimenta a lista de vistoria, sem abrir chamado.

A NOAA apaga a máscara de nuvens após 90 dias. Na referência, as nuvens são separadas pela nitidez do desenho das luzes.

**Plano Piloto.** Nenhuma área passou do corte. São 43.424 lâmpadas em cerca de 500 áreas, somadas à luz de prédios, comércio e carros: uma rua apagada muda pouco o total visto do espaço. A regra não substitui a vistoria nesses locais.

### Quantos satélites conferem cada área

- **Em uso:** NOAA-20 e NOAA-21. Uma área só entra na vistoria se os dois mostrarem a queda, cada um sozinho. Isso reduziu a lista de 67 para 51 áreas em 29/12/2026.
- **Controle:** com corte de 10%, 133 pixels caíram no NOAA-20 e só 32 nos dois. Mas 44 subiram nos dois, então a concordância elimina erro de medida e não prova falha.
- **Suomi NPP:** seria o terceiro, mas parou em 2 de novembro de 2026 ([NASA](https://www.earthdata.nasa.gov/data/alerts-outages/suomi-npp-observations-cease-november-2-2026)).
- **SDGSAT-1:** descartado. Em 30/12/2026 a equipe informou que não faz imagens de Brasília, por causa da radiação da Anomalia do Atlântico Sul.
- **FY-3E:** tem canal noturno, mas com pixel provável de 1 km, maior que o atual.

### A base da ANEEL não mostra todos os postes do Plano Piloto

Conferência em 29/12/2026, na SEPN 505, Bloco A, com uma tela do Ilumina DF alinhada às ruas oficiais do Geoportal: o aplicativo mostra 20 postes em um raio de 84 m; a base da ANEEL traz 3.

- No Plano Piloto, 52% das lâmpadas estão somadas em pontos com 5 ou mais (até 134 em um só). No resto do DF, 3%. A causa provável é a rede subterrânea: a ANEEL registra o ponto de ligação do circuito, não cada poste.
- **Efeito na ronda:** muitos postes do Plano Piloto não aparecem no mapa. Por isso, a ronda aceita marcar um poste tocando no lugar onde ele está.
- **Efeito no satélite:** a contagem de lâmpadas por área fica deslocada ali, e uma queda real podia ser descartada por "não haver poste". O sistema deixou de fazer isso no Plano Piloto. Em 29/12/2026, a mudança acrescentou 3 áreas à lista de vistoria e nenhum alerta novo.
- **Segunda conferência, na SQS 111 (Asa Sul):** três telas alinhadas aos prédios oficiais do Geoportal, com raios de 65 a 77 m. O aplicativo mostra 59 marcações, cerca de 50 postes sem as repetições. A base da ANEEL traz 1 poste nesses círculos, e nenhum poste do aplicativo tem um da ANEEL a menos de 15 m.
- São amostras de duas quadras, mas apontam na mesma direção. A camada "Poste" do Geoportal, de 2017, pode suprir a falta.

### Cruzamento com os postes da Seduh-DF

Em 29/12/2026, a Seduh-DF enviou o levantamento de postes feito a partir de fotos aéreas (2016 e 2023). **As posições não estão neste repositório:** o uso é interno até a autorização para publicar.

- O levantamento separa iluminação de rede elétrica. São cerca de 299 mil postes de iluminação sem repetição.
- **Precisão:** a distância mediana entre um poste da ANEEL e o mais próximo da Seduh é de 1,4 m.
- **Faltam na ANEEL:** cerca de 128 mil postes de iluminação da Seduh não têm nenhum da ANEEL a até 10 m. Cerca de 34.800 estão na área central, onde a ANEEL tem 19.100.
- **SQS 111:** dos cerca de 50 postes do Ilumina DF, 30 têm um da Seduh a até 15 m. Com a ANEEL, nenhum. Parte dos pares pode ser coincidência.
- **Plaquetas:** nas três telas da SQS 111, o poste selecionado mostra a plaqueta. Os três têm um poste da Seduh a 0,6, 3,1 e 4,0 m; na ANEEL, o mais próximo está a mais de 84 m. São só três casos.
- **SQS 311 (seis telas do mesmo trecho):** alinhadas a prédio, lojas e rua oficiais. Dos 16 postes do Ilumina DF, 5 têm um da Seduh a até 8 m, e os três junto à rua ficam a 0,9, 1,8 e 2,0 m. No interior da quadra, a maioria falta. As seis plaquetas consultadas ali estão de 31 a 41 m do poste mais próximo da Seduh e de 105 a 137 m do da ANEEL. A hipótese é que as copas das árvores tenham encoberto os postes baixos no levantamento aéreo. Nenhum par de postes do aplicativo parece repetido: os mais próximos ficam a 11,5 m um do outro.
- **Conclusão:** a posição da Seduh ajuda a achar o poste nas ruas, mas não basta no interior das quadras. Ali, só o cadastro da CEB IPES ou a marcação na ronda resolvem.
- **Efeito na vistoria:** refeita com os dois cadastros, a lista passa de 54 para 63 áreas. As 9 novas tinham queda medida, mas eram descartadas por terem menos de 10 lâmpadas conhecidas. As 3 áreas do Plano Piloto sem poste suficiente passam a ter. Nenhum alerta novo.
- **Limites:** quase tudo é de 2016, sem quantidade de lâmpadas nem código da CEB. Em 2023, muitos postes que tinham iluminação aparecem só como "rede elétrica".

### Primeiras falhas vistas em campo e o que o satélite enxerga

Em 29/12/2026, uma ronda na SQS 311 e na via W1 Sul encontrou **6 postes apagados**, 5 deles seguidos em 138 m da W1. A sequência já tem chamado aberto na CEB IPES, feito por uma pessoa no aplicativo oficial. O satélite não apontou nenhum. São falsos negativos, e o motivo é a escala:

- Os 6 postes caem no **mesmo quadro de 460 m**, com cerca de 148 postes nas duas bases. São perto de 4% da luz pública do quadro, se todos tiverem brilho parecido.
- Descontados os vizinhos, o quadro mudou 0,9% nas últimas 20 passagens limpas. A oscilação normal entre quadros é de 3,2% no Plano Piloto.
- Cinco deles foram comparados com as bases: todos têm um poste da Seduh a menos de 10 m (de 2,2 a 9,9 m). Na base da ANEEL, só um tem poste a menos de 10 m.

**Falso negativo, medido com apagões simulados.** O brilho de quadros afastados entre si foi reduzido nos dados reais, e a regra da vistoria (queda de 10%) foi aplicada:

| Luz perdida no quadro | Encontrados no DF | Encontrados no Plano Piloto |
| --------------------- | ----------------- | --------------------------- |
| 5%                    | 9%                | 4%                          |
| 10%                   | 44%               | 42%                         |
| 15%                   | 89%               | 96%                         |
| 20%                   | 98%               | 100%                        |

A simulação reduz todas as passagens do período, isto é, supõe um apagão que durou o tempo todo.

**Falso positivo, medido com o espelho.** Se as quedas fossem falhas, haveria bem mais quedas do que aumentos equivalentes. Não há, em nenhum corte (contagem antes de descartar áreas sem poste):

| Corte da regra | Quedas no DF | Aumentos equivalentes |
| -------------- | ------------ | --------------------- |
| 10%            | 120          | 111                   |
| 15%            | 26           | 33                    |
| 20%            | 12           | 11                    |

**Conclusão:** a lista de vistoria, sozinha, quase não se distingue do acaso, e mudar o corte não resolve. O satélite serve para apagões grandes; poste isolado ou pequena sequência só aparece na ronda ou em imagem mais nítida.

### Quedas antigas, anteriores à seca de 2026

O alerta compara com os últimos 90 dias, e a vistoria, com a seca de 2026. Uma área apagada antes disso parece normal. Por isso, o brilho da seca de 2026 e o das 20 últimas passagens limpas foram comparados com as composições mensais que vão até junho de 2025, sempre em relação à média da cidade.

| Queda mínima nos dois períodos | Áreas com 10 ou mais postes | Controle: áreas com aumento equivalente |
| ------------------------------ | --------------------------- | --------------------------------------- |
| 30%                            | 74                          | 83                                      |
| 40%                            | 20                          | 26                                      |

**O indício é fraco.** Há tantos aumentos quanto quedas, os satélites e o processamento das duas fontes são diferentes, e a troca por LED também parece queda. O segundo período aceita 5 pontos a menos. Os lugares abaixo têm a queda mais forte ou formam grupos de quadros vizinhos, e servem para priorizar a vistoria. Só uma das 74 áreas já estava na lista.

| Região           | Centro             | Queda | Quadros vizinhos |
| ---------------- | ------------------ | ----- | ---------------- |
| Lago Norte       | -15,7000, -47,8292 | 54%   | 3                |
| Gama             | -15,9500, -48,1667 | 50%   | 4                |
| Jardim Botânico  | -15,8417, -47,7792 | 48%   | 6                |
| Recanto das Emas | -15,9250, -48,1708 | 36%   | 4                |
| Santa Maria      | -15,9750, -47,9750 | 49%   | 2                |
| Santa Maria      | -16,0292, -47,9875 | 46%   | 2                |
| Lago Sul         | -15,8667, -47,9042 | 45%   | 2                |
| Lago Sul         | -15,8583, -47,9333 | 42%   | 1                |
| Ponte Alta       | -15,9458, -48,0667 | 40%   | 1                |

**Ponto cego encontrado:** 8 áreas iluminadas do Lago Sul, perto de -15,83, -47,82, não têm referência da seca. O alerta de 90 dias funciona ali, mas a regra de queda persistente e a lista de vistoria, não. Comparadas com o histórico mensal, nenhuma caiu 25% ou mais.

### Postes que o satélite pode não ver

Luz sob viaduto, em túnel ou passagem subterrânea, sob marquise ou copa fechada chega pouco ou nada ao satélite. Nesses pontos, **a falta de alerta não significa que a luz funciona**: só a vistoria no local confirma.

- A camada pública do Geoportal traz 336 viadutos, túneis e passagens subterrâneas no DF. O próprio órgão avisa que ela é só de referência, sem precisão cartográfica.
- Dentro desses contornos ou a até 8 m, a base da ANEEL tem 565 postes, com 1.423 lâmpadas (0,5% das ativas). O número real deve ser maior no Plano Piloto, porque faltam postes na base.
- Alguns desses postes podem estar em cima do viaduto, e não embaixo. A base não diz qual é o caso.
- **Exemplo:** na SQS 111, uma fileira dupla de luminárias do aplicativo cruza o Eixo W na mesma direção da passagem subterrânea que consta na camada oficial.
- A ronda mostra um aviso ao tocar em um ponto a até 8 m desses locais. As issues de alerta trazem o mesmo limite.

### Satélites brasileiros e militares

| Satélite                       | De quem é                    | Serve?                                                                                                                                                  |
| ------------------------------ | ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| CBERS-4, CBERS-4A e Amazonia-1 | INPE                         | Não encontrei produto noturno. As câmeras são para imagens de dia. Úteis para ver obras e copas de árvores.                                             |
| Lessonia-1                     | Força Aérea                  | Não. É radar: funciona à noite, mas não enxerga luz.                                                                                                    |
| SGDC-1                         | Telebras e Defesa            | Não. É de comunicação.                                                                                                                                  |
| CBERS-6 (previsto para 2028)   | INPE e China                 | Não. Será radar.                                                                                                                                        |
| DMSP                           | Militar dos EUA              | Mede luz e já passou de madrugada (1h30 às 4h30), mas com pixel maior que o atual. O arquivo da NOAA termina em junho de 2025. Serve só para histórico. |
| SDGSAT-1                       | Academia Chinesa de Ciências | Descartado: não faz imagens de Brasília.                                                                                                                |
| Jilin-1                        | Comercial, China             | Melhor detalhe: 0,92 m, em cores. Pago e sob encomenda.                                                                                                 |

Fontes: [INPE no AWS](https://registry.opendata.aws/cbers/), [satélites brasileiros](https://en.wikipedia.org/wiki/List_of_Brazilian_satellites), [MCTI](https://www.gov.br/mcti/pt-br/acompanhe-o-mcti/noticias/2026/12/brasil-investe-em-microlancador-para-colocar-satelites-em-orbita-sem-depender-de-outros-paises), [DMSP na NOAA](https://www.ncei.noaa.gov/products/dmsp-operational-linescan-system), [DMSP na EOG](https://eogdata.mines.edu/products/dmsp/), [SDGSAT-1](https://spj.science.org/doi/10.34133/remotesensing.1072), [Jilin-1](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11991364/).

### Geoportal DF

- Não encontrei foto noturna no catálogo. As imagens com data no título vão até 2021 e são diurnas.
- A camada [Poste](https://metadados.seduh.df.gov.br/geonetwork/srv/api/records/f9542dde-5c59-4610-8b38-5373ffb1a30c) traz identificação do ponto, potência, tipo de luminária e proprietário. Foi recebida da CEB em 2017 e está marcada como obsoleta. Serve para ligar o poste da ANEEL ao código da CEB. Ela não está entre as 493 camadas públicas do serviço; a conta do Geoportal pode liberar outras (ver `implantacao/geoportal.py`).
- As árvores (686.976 isoladas e 90.990 massas) estão abertas no servidor do Brasília Ambiental e podem indicar postes com risco de copa encobrindo a luz.

### Horário, tráfego e alinhamento

- NOAA-20 e NOAA-21 passam entre 0h20 e 2h30 (hora de Brasília). Não encontrei satélite diário gratuito que passe às 3h ou 4h.
- O tráfego não é a limitação: no Plano Piloto, o brilho em relação ao resto do DF é igual em fins de semana e dias úteis, e varia só 2% entre as passagens antes de 0h54 e as depois de 2h06.
- Alinhar cada passagem com a referência, usando os vizinhos (`app/alinhar.py`), reduz a oscilação por noite de 11,6% para 8,1% no Plano Piloto.
- Mesmo assim, com corte de 10%, apagar 5 das cerca de 91 lâmpadas de uma área é percebido em 11% dos casos; 10 lâmpadas, em 62%; 20 lâmpadas, em 97%. A conta é otimista: supõe que toda a luz seja pública.
- A CEB registrou 5.209 ocorrências no Plano Piloto de julho a setembro de 2026 ([fonte](https://soubrasilia.com/ceb-ipes-20980-atendimentos-iluminacao-julho-setembro-2026-como-pedir-conserto-155/)), e cada furto de cabo tem em média 164 m, cerca de 5 postes ([fonte](https://soubrasilia.com/ceb-iluminacao-passagens-subterraneas-eixao-asa-norte/)). A maioria deve ficar abaixo do que este satélite enxerga; daí a ronda no celular.

**Base da CEB.** Em uma consulta comum ao portal, 20 pontos da CEB foram comparados com a base da ANEEL: metade a até 12 m, os demais a até 61 m. Os termos do sistema proíbem copiar o conteúdo, por isso o cadastro completo foi solicitado no pedido formal.

## O que foi medido no estudo inicial

Na seca de 2025, foram 161 passagens dos satélites Suomi NPP (junho a setembro) e NOAA-20 (julho e agosto) sobre o Distrito Federal.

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
| SDGSAT-1 (China)               | 10 m em pancromático, 40 m em cores | não diária                    | não faz imagens de Brasília                                    | nenhum em Brasília                               |
| Jilin-1 (China)                | menos de 1 m                        | sob encomenda                 | comercial                                                      | ver pontos de luz individuais                    |
| CBERS-4A e Amazonia-1 (Brasil) | 2 m ou mais                         | dias                          | gratuito, INPE                                                 | imagens diurnas: árvores e obras, não luz        |

Nenhum deles é "tempo real" no sentido de vídeo contínuo: o melhor caso gratuito é uma ou duas imagens por satélite por noite.

## Postes

A BDGD da Neoenergia Brasília (ANEEL, posição de 31/12/2025) traz 309.503 pontos de iluminação pública, dos quais 266.359 ativos, praticamente todos ligados a um poste com coordenadas. O Geoportal do DF não respondeu a partir do ambiente de teste, então pode haver outra camada lá.

## Próximas etapas

Ver o [roadmap](roadmap.md).
