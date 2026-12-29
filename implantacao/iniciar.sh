#!/bin/sh
# Na primeira vez, copia os postes e as noites que vieram na imagem para o volume.
set -eu
if [ ! -f /dados/iluminacao.db ]; then
  cp -r semente/. /dados/
fi
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips '*'
