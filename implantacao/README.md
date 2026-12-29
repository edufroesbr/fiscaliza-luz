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

- A imagem é construída no GitHub (`.github/workflows/imagem.yml`). O servidor só baixa.
- O contêiner não publica portas, roda sem privilégios e tem limite de 768 MB de memória.
- O instalador acrescenta uma rota ao Caddyfile do LexFlow, com cópia de segurança. Se o Caddy recusar, ele restaura o original.
- Se o contêiner do Caddy for recriado ou o Caddyfile for substituído em uma atualização do LexFlow, rode o instalador de novo.
- **Senha:** aparece uma vez, no fim da primeira instalação. Para trocar, apague do Caddyfile as linhas entre `# fiscaliza-luz: inicio` e `# fiscaliza-luz: fim` e rode o instalador.

## Remover

```bash
docker network disconnect fiscaliza-luz-proxy lexflow_caddy
docker compose -p fiscaliza-luz -f /opt/fiscaliza-luz/docker-compose.yml down
```

Depois, apague a rota do Caddyfile e recarregue o Caddy. Os dados ficam no volume `fiscaliza-luz_dados`.
