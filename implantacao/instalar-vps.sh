#!/bin/sh
# Instala ou atualiza o Fiscaliza Luz na VPS do LexFlow, em www.lexflow.tec.br/fiscaliza-luz.
# Uso (como root na VPS): sh instalar-vps.sh [versão]     versão = prod-<commit>; sem ela, a mais recente
#
# O que muda no LexFlow: uma rota no Caddyfile (com cópia de segurança) e uma rede ligada ao Caddy.
# Nada é compilado no servidor e nenhum outro contêiner é reiniciado.
set -eu

VERSAO=${1:-latest}
REPO=edufroesbr/fiscaliza-luz
IMAGEM=${IMAGEM:-ghcr.io/$REPO:$VERSAO}
DESTINO=${DESTINO:-/opt/fiscaliza-luz}
CADDYFILE=${CADDYFILE:-/opt/lexflow/Caddyfile}
CADDY=${CADDY:-lexflow_caddy}
SITE=${SITE:-www.lexflow.tec.br}
REDE=fiscaliza-luz-proxy
export IMAGEM

falhar() {
  echo "ERRO: $*" >&2
  exit 1
}

# 1. Conferências, antes de mudar qualquer coisa
docker compose version >/dev/null 2>&1 || falhar "o Docker Compose não está disponível."
[ -f "$CADDYFILE" ] || falhar "não achei $CADDYFILE."
docker inspect "$CADDY" >/dev/null 2>&1 || falhar "não achei o contêiner $CADDY."
grep -q "^$SITE {" "$CADDYFILE" || falhar "não achei o bloco '$SITE {' em $CADDYFILE."
docker exec "$CADDY" caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1 ||
  falhar "o Caddyfile atual já tem erro. Nada foi alterado."

# 2. Contêiner
echo "Baixando $IMAGEM"
[ -n "${SEM_BAIXAR:-}" ] || docker pull -q "$IMAGEM" || falhar "não consegui baixar a imagem."
mkdir -p "$DESTINO"
if [ -z "${SEM_BAIXAR:-}" ]; then
  curl -fsSL "https://raw.githubusercontent.com/$REPO/main/implantacao/docker-compose.yml" -o "$DESTINO/docker-compose.yml"
fi
docker network inspect "$REDE" >/dev/null 2>&1 || docker network create "$REDE" >/dev/null
docker compose -p fiscaliza-luz -f "$DESTINO/docker-compose.yml" up -d

echo "Esperando o serviço responder (até 60 s)"
n=0
until docker exec fiscaliza-luz python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/ronda/')" 2>/dev/null; do
  n=$((n + 1))
  [ "$n" -lt 30 ] || falhar "o serviço não respondeu. Veja: docker logs fiscaliza-luz"
  sleep 2
done

# 3. Caddy: liga a rede e, só na primeira vez, acrescenta a rota
docker network inspect "$REDE" --format '{{range .Containers}}{{.Name}} {{end}}' | grep -qw "$CADDY" ||
  docker network connect "$REDE" "$CADDY"

SENHA=
if ! grep -q "fiscaliza-luz: inicio" "$CADDYFILE"; then
  SENHA=$(od -An -N12 -tx1 /dev/urandom | tr -d ' \n')
  HASH=$(printf '%s\n' "$SENHA" | docker exec -i "$CADDY" caddy hash-password) || falhar "o Caddy não gerou a senha."
  COPIA="$CADDYFILE.bak-fiscaliza-luz-$(date +%Y%m%d%H%M%S)"
  cp -p "$CADDYFILE" "$COPIA"
  ROTA=$(mktemp)
  NOVO=$(mktemp)
  cat >"$ROTA" <<FIM
	# fiscaliza-luz: inicio
	redir /fiscaliza-luz /fiscaliza-luz/ 308
	redir /fiscaliza-luz/painel /fiscaliza-luz/painel/ 308
	handle_path /fiscaliza-luz/painel/* {
		basic_auth {
			admin $HASH
		}
		reverse_proxy fiscaliza-luz:8000
	}
	handle_path /fiscaliza-luz/* {
		rewrite * /ronda{uri}
		reverse_proxy fiscaliza-luz:8000
	}
	# fiscaliza-luz: fim

FIM
  sed "/^$SITE {/r $ROTA" "$CADDYFILE" >"$NOVO"
  # cat, e não mv: o contêiner enxerga o arquivo pelo inode, que precisa continuar o mesmo
  cat "$NOVO" >"$CADDYFILE"
  rm -f "$ROTA" "$NOVO"
  if ! docker exec "$CADDY" caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1 ||
    ! docker exec "$CADDY" caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1; then
    cat "$COPIA" >"$CADDYFILE"
    docker exec "$CADDY" caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1 || true
    falhar "o Caddy recusou a rota. O Caddyfile original foi restaurado."
  fi
  echo "Cópia do Caddyfile anterior: $COPIA"
fi

echo
echo "Pronto."
echo "  Ronda (pública):    https://$SITE/fiscaliza-luz/"
echo "  Painel (com senha): https://$SITE/fiscaliza-luz/painel/"
if [ -n "$SENHA" ]; then
  echo "  Usuário: admin   Senha: $SENHA"
  echo "  Guarde a senha agora: ela não fica gravada em lugar nenhum."
fi
