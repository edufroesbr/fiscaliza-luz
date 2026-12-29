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

1. Abra <https://www.sdgsat.ac.cn/register> e crie a conta. O titular do projeto deve usar os próprios dados e aceitar os termos ele mesmo.
2. Leia os termos e anote: permite uso não acadêmico? Permite publicar resultados? Exige citação?
3. Entre e abra **Data Access**. Preencha:
   - **Área:** latitude de -16,06 a -15,49; longitude de -48,29 a -47,30. Só o Plano Piloto: de -15,84 a -15,73 e de -47,94 a -47,85.
   - **Sensor:** GLI (Glimmer Imager), o de luz noturna. Os outros, MSI e TIS, não servem aqui.
   - **Período:** junho a dezembro de 2026. Se não houver nada, amplie para 2025.
   - **Nuvens:** o mínimo possível.
4. Anote todas as datas encontradas, mesmo as que não baixar.
5. Baixe pelo menos duas noites limpas da mesma área, em meses diferentes. Com uma só, não há como comparar. Prefira o nível de processamento mais alto que já venha com coordenadas.
6. Se a cota acabar, há pedido de cota em **Proposal Submission**. Texto sugerido: _"Civic project to detect public street lighting failures in Brasília, Brazil, by comparing SDGSAT-1 GLI night images over time. Study area: 16.06°S–15.49°S, 48.29°W–47.30°W."_

**Entregar:** a lista de datas, os termos de uso e os arquivos `.zip`, sem abrir nem renomear.

Ajuda: [manual do usuário](https://sdgs.un.org/sites/default/files/2025-08/CBAS%20SDGSAT-1%20User%20Manual.pdf), em inglês. Os nomes dos menus podem ter mudado.

### 2. Conferir os postes com o Ilumina DF

Faça 5 capturas de tela do mapa do app, com os postes em azul e os nomes das ruas visíveis:

- 700 Norte
- 110 Norte
- 115 Sul
- Eixão, em qualquer trecho
- Ceilândia

Anote o endereço de cada uma. Se o código do poste aparecer ao tocar nele, capture também. São só essas amostras, feitas à mão: os termos do app proíbem copiar a base.

### 3. Vistoria à noite

Visite os alertas abertos e as áreas para vistoria. Para cada lugar, anote data, hora, endereço e quantas lâmpadas estão apagadas. **Anote também quando estiver tudo aceso:** isso mostra onde o sistema erra. Comece pelos alertas 1 e 2; do 3 ao 8, o indício é mais fraco. Vá acompanhado e não pare o carro em local perigoso.

### 4. Pedido à CEB IPES

Revise e envie o [pedido de dados e de integração](pedido-ceb-ipes.md). Guarde o número do protocolo. Quem assina é o titular do projeto.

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
