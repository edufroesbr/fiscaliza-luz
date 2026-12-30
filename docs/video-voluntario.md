# Vídeo de voluntários

Como o vídeo gravado no carro ajuda a achar postes apagados, como o envio é protegido e o que aproveitamos de outros projetos. Pesquisa de 30/12/2026.

## Como funciona

1. No painel, em **Trajetos enviados**, o responsável cria um link de convite para cada voluntário.
2. O voluntário grava em [Gravar trajeto](ronda/trajeto.html), com o carro sem passageiro, e envia de preferência no Wi-Fi: cerca de 15 MB por minuto.
3. O servidor converte o vídeo, procura os postes do cadastro e apaga o vídeo e o trajeto.
4. O painel mostra os postes vistos apagados em **duas noites ou mais**. Uma pessoa confere no local antes de abrir chamado.

## Proteção do envio

| Risco                           | Proteção                                                                                                                                                                                                                    |
| ------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Estranho enviando arquivos      | Só com convite, que vence e pode ser cancelado. O servidor guarda só o resumo do código                                                                                                                                     |
| Arquivo disfarçado de vídeo     | Conferência do início do arquivo na primeira parte; só passam os formatos que a página grava                                                                                                                                |
| Vídeo feito para atacar         | Aberto em contêiner separado, sem rede, sem banco e sem privilégios, com limite de tempo e memória. O leitor de vídeo é posterior à correção da [falha PixelSmash](https://security-tracker.debian.org/CVE-2026-8461), de 2026 |
| Conteúdo indesejado             | Recusa vídeo de dia, de outro tamanho ou com trajeto impossível ou fora do DF. **Nenhum vídeo é publicado nem exibido**                                                                                                     |
| Servidor cheio                  | 300 MB por vídeo, 10 envios por dia por convite, 3 GB na fila e 3 GB sempre livres no disco                                                                                                                                 |
| Exposição de pessoas e trajetos | Sem som; só a parte de cima da imagem; vídeo e trajeto apagados após a análise; o voluntário pode apagar o que enviou                                                                                                       |

Nenhuma proteção é total. Um voluntário convidado ainda pode filmar algo indevido à noite, mas a imagem é apagada sem que ninguém a veja. Antes de um piloto com empresas, falta revisar o termo de uso e a LGPD com quem for parceiro.

## Projetos parecidos

| Projeto                                                                                                                                                                                                                                                                                   | O que faz                                                                                             | Serve para nós?                                                                                                                                 |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| [RoadDamageMapper](https://github.com/arshiya-prog/RoadDamageMapper) (Índia)                                                                                                                                                                                                              | Buracos por celular no carro, com GPS, comparação entre viagens e lista de prioridades                | **Mais parecido.** Aproveitamos ideias: envio em partes e comparação entre passagens. Não tem licença publicada, então o código não foi copiado |
| [pothole-dashcam-survey](https://github.com/ranmdy/pothole-dashcam-survey) (Nigéria)                                                                                                                                                                                                      | Buracos em vídeo, com nota por trecho de rua                                                          | Licença MIT. Modelo de relatório por trecho                                                                                                     |
| [YOLO-Streetlights](https://github.com/sungggat/YOLO-Streetlights) (Cazaquistão)                                                                                                                                                                                                          | Luminárias em vídeo noturno de carro; [estudo](https://doi.org/10.3390/sym17081294) com 4.260 imagens | **Tema igual ao nosso.** O repositório público só tem 9 imagens; vale pedir o conjunto aos autores                                              |
| [nighttime-streetlight-detection](https://github.com/arin-b/nighttime-streetlight-detection)                                                                                                                                                                                              | Classifica luminária como acesa, apagada ou piscando                                                  | Visto só em resumo de busca; código e licença a conferir                                                                                        |
| [Night-Time Street Light Audit](https://github.com/gopichand909/Nighttime-Street-Light-Functional-Audit-Using-Computer-Vision-on-Edge-Device) (Índia)                                                                                                                                     | Classifica acesa ou apagada em um aparelho pequeno, no carro                                          | Visto só em resumo de busca; os autores dizem que faltam exemplos de lâmpada apagada                                                            |
| [Maringá](https://maringapost.com.br/2026/12/03/muralha-digital-caminhoes-de-lixo-terao-cameras-com-inteligencia-artificial-para-mapear-buracos-e-flagrar-infracoes-no-transito/) e [Manaus](https://techamazonia.com/manaus-usa-inteligencia-artificial-para-detectar-buracos-nas-ruas/) | Câmera em caminhão de lixo e em ônibus, para buracos                                                  | Mostra que prefeituras já contratam isso. Nenhum dos dois cita poste apagado                                                                    |

### O modelo de buraco não acha poste apagado

- Ele foi treinado **de dia, olhando para o chão**. O próprio RoadDamageMapper avisa quando a cena é escura demais para confiar.
- O buraco aparece na imagem. **A lâmpada apagada quase não aparece:** o que se vê é a falta de luz. Por isso é preciso saber onde o poste deveria estar.
- O que se aproveita é o caminho em volta: gravar, enviar, ligar imagem e posição, juntar passagens e priorizar.

### Plano para a visão computacional

1. **Agora:** cadastro de postes mais busca de luz na direção de cada um (`app/trajeto.py`). Não precisa de treino.
2. **Com vídeos reais:** marcar luminárias acesas e apagadas em imagens de Brasília, cedidas para esse fim, e treinar um detector.
3. **Licença:** o YOLO da Ultralytics usa a [AGPL-3.0](https://ultralytics.com/licenses), que obriga a abrir o código de todo o serviço ou a pagar licença. Preferir um detector de licença permissiva, a conferir antes do uso.
4. **Medir:** o detector só entra em uso depois de superar a versão sem treino nos mesmos casos conferidos.

## Transmissão ao vivo

**Por enquanto, não vale a pena.** Lâmpada apagada não exige resposta em segundos, e o vídeo gravado traz a mesma informação.

|                     | Gravar e enviar depois                 | Ao vivo                                                    |
| ------------------- | -------------------------------------- | ---------------------------------------------------------- |
| Dados do motorista  | Pode esperar o Wi-Fi                   | Cerca de 0,9 GB por hora no plano dele, na mesma qualidade |
| Sem sinal           | Nada se perde                          | Trechos se perdem ou perdem nitidez                        |
| Servidor            | Analisa um por vez                     | Precisa abrir todos ao mesmo tempo                         |
| Conteúdo indesejado | Conferido antes de qualquer uso        | Chega sem conferência                                      |
| Segurança           | Trajeto conhecido só depois, e apagado | Mostra onde o motorista está naquele momento               |

Lives em redes sociais são piores: não entregam a posição do carro junto da imagem e expõem o motorista e quem passa na rua.

**O caminho melhor no futuro** é analisar no próprio celular e enviar só o resultado: poste, noite e aceso ou apagado. Nenhum vídeo sairia do aparelho. Depende de medir o acerto com vídeos reais primeiro.

## O que o carro não cobre

De 25% a 31% dos postes ficam longe demais da rua. Veja as medidas e as outras fontes em [detecção automática](deteccao-automatica.md#o-que-cada-fonte-não-cobre).
