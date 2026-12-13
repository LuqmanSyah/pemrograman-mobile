FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /code

# Produksi: INSTALL_DEV=false agar paket pengujian tidak ikut terpasang.
ARG INSTALL_DEV=true

# Dependensi dipasang lebih dulu agar layer ini di-cache.
COPY requirements.txt requirements-dev.txt ./
RUN if [ "$INSTALL_DEV" = "true" ]; then \
      pip install --no-cache-dir -r requirements-dev.txt; \
    else \
      pip install --no-cache-dir -r requirements.txt; \
    fi

COPY . .

EXPOSE 8000
CMD ["sh", "start.sh"]
