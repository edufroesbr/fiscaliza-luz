# Guia para quem vai ajudar

Leia esta página antes de começar. Ela serve para uma pessoa ou para outro assistente de IA.

## O projeto em um minuto

O **Fiscaliza Luz** procura falhas na iluminação pública de Brasília e prepara o pedido de conserto para a CEB IPES.

1. Todo dia, satélites da NOAA medem o brilho da cidade à noite. O sistema compara com as noites anteriores.
2. Queda forte e recente, em lugar com postes, vira um alerta em [Issues](https://github.com/edufroesbr/fiscaliza-luz/issues), com imagens e texto pronto.
3. Queda fraca vira "área para vistoria".
4. Na ronda pelo celular, a pessoa toca no poste apagado e copia o texto para o Ilumina DF. O registro na CEB é sempre feito por uma pessoa.

**O que ainda falta:** cada ponto da imagem da NOAA cobre cerca de 460 m, então poucas lâmpadas apagadas passam despercebidas. E a base de postes da ANEEL é incompleta no Plano Piloto. As tarefas abaixo atacam esses dois problemas. Detalhes em [piloto-brasilia.md](piloto-brasilia.md).

## Tarefas

São independentes: podem ser feitas ao mesmo tempo e em qualquer ordem.

### 1. Fotos noturnas da NASA (prioridade)

O SDGSAT-1 foi descartado: em 30/12/2026 a equipe respondeu que não faz imagens de Brasília.

A NASA tem fotos noturnas de Brasília feitas da Estação Espacial e recebe [pedidos de fotos novas](https://eol.jsc.nasa.gov/RequestNewImagery). O pedido fica mais forte com um pesquisador. **Procure um professor** da UnB, do IFB ou de outra instituição, de geografia, sensoriamento remoto ou engenharia elétrica, que aceite apoiar a proposta. Só o titular envia o pedido.

### 2. Conferir os postes com o Ilumina DF

Faça 5 capturas de tela do mapa do app, com os postes em azul e os nomes das ruas visíveis:

- 700 Norte
- 110 Norte
- 115 Sul
- Eixão, em qualquer trecho
- Ceilândia

Anote o endereço de cada uma. Se o código do poste aparecer ao tocar nele, capture também. São só essas amostras, feitas à mão: os termos do app proíbem copiar a base.

### 3. Vistoria à noite

Visite os alertas abertos e as áreas para vistoria. Para cada lugar, anote data, hora, endereço e quantas lâmpadas estão apagadas. **Anote também quando estiver tudo aceso:** isso mostra onde o sistema erra. Comece pelos alertas 1 e 2; do 3 ao 8, o indício é mais fraco. Depois, veja as [quedas antigas](piloto-brasilia.md#quedas-antigas-anteriores-à-seca-de-2026). Vá acompanhado e não pare o carro em local perigoso.

### 4. Pedido à CEB IPES

**Enviado em 29/12/2026 pelo Participa DF.** Não envie outro. O titular guarda o protocolo e acompanha a resposta. Texto de base: [pedido de dados e de integração](pedido-ceb-ipes.md).

### 5. Preço do Jilin-1

**Pergunte primeiro** se há imagem noturna de Brasília e se a radiação da Anomalia do Atlântico Sul prejudica a captura. Satélite comercial com detalhe de até 0,92 m. Peça a um revendedor o preço de uma imagem **noturna** do Plano Piloto (cerca de 120 km²), a área mínima de compra, o prazo e a licença de uso. É só cotação: não contrate nada.

## Só o titular faz

- Instalar no servidor: [implantacao](../implantacao/README.md).
- Baixar os postes do Geoportal com o login dele, com o `geoportal.py`.

## Regras

- Não envie senhas por mensagem, GitHub ou conversa com IA. Cada pessoa digita a própria senha, no próprio site.
- Não crie contas com dados inventados ou de outra pessoa.
- Não faça engenharia reversa nem cópia automática do Ilumina DF.
- Não registre chamado na CEB sem ver a lâmpada apagada no local.
- Este repositório é público: não coloque aqui nomes, telefones, e-mails nem os arquivos do satélite.

## Como entregar

Mande tudo ao titular do projeto, neste modelo:

```text
Tarefa:
O que foi feito:
O que encontrei (com data e endereço ou link):
O que não consegui e por quê:
Arquivos:
```
