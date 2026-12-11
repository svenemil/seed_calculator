FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Europe/Oslo

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Lagrede input skal overleve Update. compose-filen monterer et navngitt volum her,
# men VOLUME gjør at data overlever også uten det (anonymt volum).
RUN useradd --create-home --uid 1000 seed \
    && mkdir -p /data \
    && chown seed:seed /data
VOLUME /data
ENV SEED_DB_PATH=/data/seeds.db

# Versjonen, satt av .github/workflows/bilder.yml. Skrives i loggen og vises i appen.
ARG SEED_BYGG="egen bygging"
ENV SEED_BYGG=$SEED_BYGG

USER seed
EXPOSE 8000

HEALTHCHECK --interval=60s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
