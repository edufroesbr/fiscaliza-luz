# Servidor

O sistema roda na VPS do LexFlow, em contêiner isolado:

| Endereço                                           | O que é                                           |
| -------------------------------------------------- | ------------------------------------------------- |
| <https://www.lexflow.tec.br/fiscaliza-luz/>        | Ronda no celular, pública                         |
| <https://www.lexflow.tec.br/fiscaliza-luz/painel/> | Painel de análise e chamados, com usuário e senha |

## Instalar ou atualizar

No terminal da VPS, como root:

```bash
curl -fsSL https://raw.githubusercontent.com/edufroesbr/fiscaliza-luz/main/implantacao/instalar-vps.sh -o /root/fiscaliza-luz.sh && sh /root/fiscaliza-luz.sh
```

Para uma versão específica ou para voltar atrás: `sh /root/fiscaliza-luz.sh prod-<commit>`.

- A imagem é construída no GitHub (`.github/workflows/imagem.yml`) e publicada nas Releases. O servidor só baixa e confere a integridade.
- O contêiner não publica portas, roda sem privilégios e tem limite de 768 MB de memória.
- Um segundo contêiner, `fiscaliza-luz-verificador`, abre os vídeos dos voluntários. Ele não tem rede nem acesso ao banco e usa até 512 MB. Os convites são criados no painel, em **Trajetos enviados**.
- Para conferir o envio depois de instalar: `curl -fsSL https://raw.githubusercontent.com/edufroesbr/fiscaliza-luz/main/implantacao/conferir-envio.py | docker exec -i fiscaliza-luz python -`
- O instalador acrescenta uma rota ao Caddyfile do LexFlow, com cópia de segurança. Se o Caddy recusar, ele restaura o original.
- Se o contêiner do Caddy for recriado ou o Caddyfile for substituído em uma atualização do LexFlow, rode o instalador de novo.
- **Senha:** aparece uma vez, no fim da primeira instalação. Para trocar, apague do Caddyfile as linhas entre `# fiscaliza-luz: inicio` e `# fiscaliza-luz: fim` e rode o instalador.

## Postes do Geoportal DF, com o seu login

A conta do [Geoportal](https://www.ide.df.gov.br/geoportal/) (CPF e senha) pode liberar camadas que não são públicas. O programa abaixo roda no servidor, pede o seu login na tela e baixa a camada de postes, se a sua conta tiver acesso.

```bash
curl -fsSL https://raw.githubusercontent.com/edufroesbr/fiscaliza-luz/main/implantacao/geoportal.py -o /opt/fiscaliza-luz/geoportal.py && python3 /opt/fiscaliza-luz/geoportal.py
```

A senha é enviada só ao Geoportal, não aparece na tela e não fica gravada. A lista do que a conta enxerga fica em `/opt/fiscaliza-luz/geoportal-camadas.txt`, e os postes, em um arquivo `.geojson.gz` na mesma pasta.

Se a senha sumir ou for recusada ao digitar símbolos, acrescente `--mostrar-senha` ao fim do comando: ela aparece enquanto você digita, e a tela é limpa em seguida.

Para não digitar toda vez, copie `geoportal.env.example` para `/opt/fiscaliza-luz/geoportal.env`, preencha e apague o arquivo ao terminar.

## Remover

```bash
docker network disconnect fiscaliza-luz-proxy lexflow_caddy
docker rm -f fiscaliza-luz fiscaliza-luz-verificador
```

Depois, apague a rota do Caddyfile e recarregue o Caddy. Os dados ficam no volume `fiscaliza-luz_dados`.
