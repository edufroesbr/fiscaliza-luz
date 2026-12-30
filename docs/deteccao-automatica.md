# Detectar a falha sem ninguém no local

**Objetivo:** apontar a luz apagada sem depender do morador e abrir o chamado sozinho quando o acerto comprovado for de pelo menos 95%.

**Conclusão:** nenhum satélite gratuito diário chega ao poste. O caminho é somar três camadas: a telegestão da própria CEB IPES, câmera em veículos que já rodam à noite e satélite para apagões grandes e para escolher onde olhar.

## Que nitidez é necessária

Conta feita com os 204.127 postes da base da ANEEL, supondo brilho igual e só luz pública. Mostra quanto da luz do quadro some quando os postes apagam (mediana):

| Tamanho do quadro | 1 poste apagado | 5 postes vizinhos apagados |
| ----------------- | --------------- | -------------------------- |
| 460 m (atual)     | 1,3%            | 5,6%                       |
| 130 m             | 12,5%           | 43%                        |
| 40 m              | 100%            | 100%                       |

A distância mediana entre postes vizinhos é de 28 m. Por isso, juntar mais satélites de 460 m reduz a oscilação, mas não separa um poste do outro. Com luz de comércio, casas e carros, os valores reais são menores.

## O que cada tecnologia enxerga

| Alternativa                             | Enxerga 1 poste? | Enxerga sequência? | Situação                                                                                                                                                                                                                                                                                                                                                                   |
| --------------------------------------- | ---------------- | ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| NOAA-20 e NOAA-21, já em uso            | Não              | Só apagão grande   | Gratuito, toda noite                                                                                                                                                                                                                                                                                                                                                       |
| Calor por satélite                      | Não              | Não                | Cinco a nove luminárias de 100 W aquecem um quadro de 70 a 100 m em menos de 0,01 °C, pela nossa conta. A variação natural da noite é muito maior                                                                                                                                                                                                                          |
| Infravermelho                           | Não              | Não                | A assinatura infravermelha usada em estudos é a da [lâmpada de sódio](https://arxiv.org/pdf/2409.13111), que o DF já trocou por LED                                                                                                                                                                                                                                        |
| Radar                                   | Não              | Não                | Não mede luz                                                                                                                                                                                                                                                                                                                                                               |
| SDGSAT-1, 10 m                          | –                | –                  | **Descartado.** Em 30/12/2026 a equipe respondeu que não faz imagens de Brasília: a radiação da Anomalia do Atlântico Sul afeta os instrumentos                                                                                                                                                                                                                            |
| Foto da Estação Espacial (NASA)         | Não              | Só trecho longo    | Gratuita, mas ocasional. A melhor de Brasília é de 20/05/2025; ver abaixo                                                                                                                                                                                                                                                                                                  |
| Haishao-1, 10 m                         | Talvez           | Provável           | Satélite chinês com [sensor noturno](https://doi.org/10.3390/rs18132071). Cobertura de Brasília e acesso aos dados não confirmados                                                                                                                                                                                                                                         |
| Jilin-1, cerca de 1 m                   | Em parte         | Sim                | Pago. Um revendedor anuncia [arquivo noturno a US$ 16 por km², mínimo de 25 km²](https://apollomapping.com/jilin-1-nighttime-satellite-imagery); preço e imagens de Brasília a confirmar. Estudos citam [cerca de 90%](https://ieeexplore.ieee.org/document/8981880) na posição dos postes e [F1 de 0,71](https://eprints.whiterose.ac.uk/199349/) em Quito: abaixo de 95% |
| Drone à noite                           | Sim              | Sim                | Exige autorização de voo; bom para conferir área, não para vigiar a cidade                                                                                                                                                                                                                                                                                                 |
| Câmera em veículo                       | Sim              | Sim                | Testada pelo [MIT](https://news.mit.edu/2016/drive-monitoring-urban-streetlights-0916) em quatro cidades. Pode ir em ônibus ou caminhão de lixo. Taxa de acerto não encontrada                                                                                                                                                                                             |
| Medidor no quadro de comando            | Não              | Sim                | Vê o circuito inteiro cair; depende da CEB IPES                                                                                                                                                                                                                                                                                                                            |
| Telegestão (a luminária avisa que caiu) | Sim              | Sim                | Prevista no contrato da CEB IPES, ver abaixo                                                                                                                                                                                                                                                                                                                               |

Os estudos foram vistos em resumos de busca; os textos completos ainda precisam ser lidos.

## A telegestão está no contrato

O Caderno de Encargos da concessão (Anexo I, dezembro de 2023), publicado no site da CEB, prevê:

- **Item 6.1:** telegestão em **15% dos pontos**, 7,5% no segundo ano e 7,5% no terceiro, funcionando 24 horas.
- **Item 6.2:** o sistema deve verificar falhas nas luminárias, usar protocolos abertos e se adaptar a outros sistemas do poder concedente.
- **Manutenção:** a concessionária deve fazer **rondas diurnas e noturnas**, sobretudo onde não há telegestão, e lançar no sistema o ponto apagado à noite.

Não encontramos quantos pontos já estão conectados. É a primeira pergunta a fazer.

### Pergunta para o pedido de acesso à informação

> Com base na Lei 12.527/2011 e no Caderno de Encargos da concessão de iluminação pública (itens 6 e 13.5), solicito: 1) a data de início da concessão e o cronograma aprovado da telegestão; 2) quantos pontos têm telegestão hoje, por região administrativa, e a lista de logradouros atendidos; 3) quantas falhas a telegestão apontou nos últimos 12 meses, quantas foram confirmadas e o tempo médio de reparo; 4) a frequência e as rotas das rondas noturnas e quantas falhas elas registraram no mesmo período; 5) se esses dados podem ser publicados ou acessados por API, sem dados pessoais.

## Como as camadas trabalham juntas

1. **Telegestão ou quadro de comando** aponta a falha: maior confiança.
2. **Câmera em veículo** cobre os pontos sem telegestão. O poste só é suspeito se aparecer apagado em duas passagens, em noites diferentes, com os vizinhos acesos ou a sequência inteira apagada.
3. **Satélite** aponta apagões grandes e define por onde o veículo passa primeiro.
4. **Cadastro** liga a posição à plaqueta e confere se já existe chamado.

### O que cada fonte não cobre

Medimos a distância de cada poste até a rua mais próxima, com as vias públicas oficiais do [Geoportal DF](https://www.ide.df.gov.br/geoportal/) (cerca de 7.700 km de logradouros). O carro só enxerga bem o poste que está a até uns 20 m do eixo da rua:

| Base de postes | Postes  | A até 20 m de rua pública | Fora do alcance do carro |
| -------------- | ------- | ------------------------- | ------------------------ |
| ANEEL          | 204.127 | 75%                       | 25%                      |
| Seduh-DF       | 299.555 | 69%                       | 31%                      |

É o melhor caso, com todas as ruas gravadas e sem árvore na frente. Ficam de fora interior de quadra, praça, parque, passarela e calçada. Nesses lugares, a fonte é outra: morador com a ronda a pé, prefeitura de quadra, câmera de condomínio, telegestão e, em áreas abertas, drone autorizado. O satélite não resolve essa lacuna, porque não vê poste.

## De onde vêm as imagens

Não encontramos vídeo público, noturno e com posição das ruas do DF. As fontes possíveis:

| Fonte                                                                                | Situação                                                                                                                                                                                                                     |
| ------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Celular em carro voluntário                                                          | Pronto para teste: página [Gravar trajeto](ronda/trajeto.html) da ronda. Grava a parte de cima da imagem, sem som, e a posição; nada sai do aparelho sozinho. Com convite, dá para [enviar ao servidor](video-voluntario.md) |
| Câmeras do [DF 360](https://soubrasilia.com/cadastrar-camera-df-360-requisitos-ssp/) | Rede da Segurança Pública, com câmeras do governo e de condomínios. As imagens não são abertas. O pedido seria só o aviso "rua escura", sem imagem de pessoas                                                                |
| Câmera do próprio condomínio                                                         | O dono pode autorizar direto. Câmera fixa compara a mesma cena todas as noites                                                                                                                                               |
| Ônibus                                                                               | O [GPS da frota](https://soubrasilia.com/?p=12283) é usado no DF no Ponto. Não encontramos câmera voltada para a rua com acesso público; exige acordo com a Semob                                                            |
| Caminhão de lixo e carros da CEB IPES                                                | Exige acordo com o SLU e a CEB IPES. A concessionária já é obrigada a fazer ronda noturna                                                                                                                                    |
| Fotos de rua abertas (Mapillary)                                                     | A comunidade [desaconselha foto à noite](https://forum.mapillary.com/t/night-photos-or-not/198?page=3); serve para ver onde há poste, não se está aceso                                                                      |

### Protótipo da câmera

`app/trajeto.py` calcula onde cada poste deveria aparecer na imagem e verifica se há luz ali. Na dúvida, não acusa. Foi testado só com imagens simuladas: **ainda não há acerto medido em rua de verdade.**

- Copa de árvore na frente pode parecer poste apagado; farol, janela e semáforo podem esconder um apagado.
- Poste isolado tende a ficar "em dúvida", porque a luz do vizinho aparece na mesma direção. A primeira versão mira sequências.
- Depende da posição correta dos postes, que na base da ANEEL falha no Plano Piloto.

## Quando abrir chamado sozinho

Não basta acertar 95% em poucos casos. Para afirmar, com 95% de confiança, que o acerto é de pelo menos 95%, cada detector precisa de uma sequência de casos conferidos no local à noite:

| Erros encontrados | Casos conferidos necessários |
| ----------------- | ---------------------------- |
| 0                 | 59                           |
| 1                 | 93                           |
| 2                 | 124                          |
| 3                 | 153                          |

- A amostra deve ser sorteada, com regiões diferentes, e a regra não pode mudar durante o teste.
- A resposta "não houve necessidade de reparo" não conta sozinha como erro: a luz pode ter voltado antes da visita.
- **Precisão não mede o que ficou de fora.** Em um trecho sorteado, todos os postes devem ser vistos, para saber quantos apagados o sistema perdeu.
- Se o acerto recente cair abaixo de 95%, a abertura automática para.
- O envio automático também depende de **autorização da CEB IPES**: os termos do portal limitam o uso a fins pessoais.

### Onde o satélite atual está

Teste do espelho em 3.833 quadros com 10 ou mais postes, com as 20 últimas passagens contra as até 41 anteriores. Quedas verdadeiras deveriam superar os aumentos:

| Corte | Quedas | Aumentos |
| ----- | ------ | -------- |
| 10%   | 110    | 111      |
| 15%   | 22     | 22       |
| 20%   | 7      | 3        |
| 30%   | 0      | 0        |

Não há corte com quedas suficientes para comprovar 95%. A partir de 30% o alarme falso é raro, mas só um apagão muito grande chega lá. **O satélite atual não deve abrir chamado sozinho.**

## Fotos noturnas da Estação Espacial

O [arquivo da NASA](https://eol.jsc.nasa.gov) tem fotos de Brasília à noite feitas por astronautas. Encontramos séries de 08/01/2011, com lente de 180 mm, e de 20 e 21/05/2025, com lentes de 400 e 200 mm. A busca não ficou completa: o site não respondeu para algumas missões.

A mais nítida é a [ISS073-E-119259](https://eol.jsc.nasa.gov/SearchPhotos/photo.pl?mission=ISS073&roll=E&frame=119259), de 20/05/2025 às 3h04 de Brasília. Nela aparecem as superquadras, o Eixão e a W3. Cada pixel cobre de 6 a 8 m, mas o borrão chega a cerca de 65 a 100 m, pela nossa medida. O satélite em uso tem quadro de 460 m.

- **Serve para:** ver vias e áreas sem luz naquela noite e conferir o mapa.
- **Não serve para:** apontar um poste, vigiar toda noite ou abrir chamado. Também não separa poste de fachada.
- **Fotos novas:** a NASA recebe [pedidos de pesquisa](https://eol.jsc.nasa.gov/RequestNewImagery) sem cobrar pela imagem. A equipe avalia a proposta, e não há data garantida.
- **Crédito exigido:** "Image courtesy of the Earth Science and Remote Sensing Unit, NASA Johnson Space Center".

A Starlink é uma rede de internet: não encontramos imagens da Terra oferecidas por ela ao público.

## Ordem de trabalho

1. Pedir os dados da telegestão e das rondas.
2. Testar câmera de celular em carro no trecho da SQS 311 e da W1, onde já há postes conferidos.
3. Pedir à NASA fotos noturnas novas de Brasília, com lente de 400 ou 800 mm.
4. Pedir cotação do Jilin-1, perguntando antes se há imagem noturna de Brasília sem o efeito da radiação.
5. Procurar um parceiro com autorização de voo para fotografar uma área à noite com drone ou avião.
6. Juntar os 59 casos conferidos e pedir a autorização de envio automático.
