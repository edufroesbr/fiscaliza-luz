# Contexto: raiz do repositório, com os postes da ANEEL já importados em .dados/.
FROM python:3.13-slim
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY implantacao/iniciar.sh .
COPY app app
COPY docs/ronda docs/ronda
COPY .dados semente
RUN useradd --uid 10001 fiscaliza && mkdir -p /dados /envios/entrada /envios/saida && chown -R fiscaliza /dados /envios
USER fiscaliza
ENV ILUMINACAO_DB=/dados/iluminacao.db ILUMINACAO_CACHE=/dados/cache ILUMINACAO_PROCESSOS=2 \
    ENVIOS_PASTA=/envios \
    MPLCONFIGDIR=/tmp HOME=/tmp PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s \
    CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/ronda/', timeout=4)"
CMD ["sh", "iniciar.sh"]
