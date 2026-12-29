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

### 1. Imagens noturnas do SDGSAT-1 (prioridade)

Satélite chinês com imagem noturna de 10 m, gratuita para quem se cadastra. **Dúvida principal: existe imagem noturna recente de Brasília?**

**Situação em 29/12/2026: cadastro enviado, aprovação pendente.** Não crie outra conta. O e-mail do titular é acompanhado todos os dias, e ele avisa quando houver resposta. Nenhuma imagem foi baixada.

**Termos de uso:** os dados servem só para pesquisa científica ligada aos Objetivos de Desenvolvimento Sustentável (ODS), com citação da fonte. São proibidos o uso comercial e a transferência, venda ou redistribuição sem autorização. Por isso, só o titular da conta baixa e guarda os arquivos. Não peça nem repasse os `.zip`.

Depois da aprovação, o titular:

1. Entra em <https://data.sdgsat.ac.cn/login>. A senha é só dele.
2. Confere a cota de imagens. O manual oficial fala em 20, mas isso só se confirma dentro da conta. Se ela não aparecer depois de alguns dias, pode escrever para `sdgsat1@cbas.ac.cn`.
3. Abre a busca, em <https://data.sdgsat.ac.cn/dataQuery>, e preenche:
   - **Área:** latitude de -16,06 a -15,49; longitude de -48,29 a -47,30. Só o Plano Piloto: de -15,84 a -15,73 e de -47,94 a -47,85.
   - **Sensor:** GIU (Glimmer), o de luz noturna. MII e TIS não servem aqui.
   - **Nível (Product Grade):** L4A, a confirmar na conta.
   - **Período:** junho a dezembro de 2026. Se não houver nada, amplia para 2025.
   - **Nuvens:** o mínimo possível.
4. **Antes de baixar qualquer coisa**, anota o que existe: datas, cobertura da área e nuvens.
5. Decide o que baixar. São necessárias pelo menos duas noites limpas da mesma área, em meses diferentes. Com uma só, não há como comparar.

**O ajudante pode:** orientar a busca, organizar a lista de datas e redigir em inglês a pergunta ao CBAS sobre os termos (veja abaixo). **Entregar:** só a lista do que existe.

**Pergunta ao CBAS, a enviar pelo titular se ele aprovar:** _"I registered for the SDGSAT-1 Open Science Program. My non-commercial civic project compares GIU night images to detect public street lighting failures in Brasília, Brazil (SDG 11). May I (1) process the images with third-party cloud or AI tools, and (2) publish derived results, such as maps of areas with reduced brightness, with proper citation, without sharing the original files?"_

Ajuda: [manual do usuário](https://sdgs.un.org/sites/default/files/2025-08/CBAS%20SDGSAT-1%20User%20Manual.pdf), em inglês, com telas de cada passo.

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

Satélite comercial com detalhe de até 0,92 m. Peça a um revendedor o preço de uma imagem **noturna** do Plano Piloto (cerca de 120 km²), a área mínima de compra, o prazo e a licença de uso. É só cotação: não contrate nada.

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
