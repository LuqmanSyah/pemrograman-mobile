FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /code

# INSTALL_DEV=true (bawaan, pengembangan): semua paket termasuk ML dan pytest.
# Produksi: INSTALL_DEV=false. API cukup requirements.txt; worker pelatihan
# (M5) memakai INSTALL_ML=true agar paket ML ikut terpasang.
ARG INSTALL_DEV=true
ARG INSTALL_ML=false

# LightGBM memakai OpenMP (libgomp1), yang tidak ada di image slim.
RUN if [ "$INSTALL_DEV" = "true" ] || [ "$INSTALL_ML" = "true" ]; then \
      apt-get update && apt-get install -y --no-install-recommends libgomp1 \
      && rm -rf /var/lib/apt/lists/*; \
    fi

# Dependensi dipasang lebih dulu agar layer ini di-cache.
COPY requirements.txt requirements-ml.txt requirements-dev.txt ./
RUN if [ "$INSTALL_DEV" = "true" ]; then \
      pip install --no-cache-dir -r requirements-dev.txt; \
    elif [ "$INSTALL_ML" = "true" ]; then \
      pip install --no-cache-dir -r requirements-ml.txt; \
    else \
      pip install --no-cache-dir -r requirements.txt; \
    fi

COPY . .

EXPOSE 8000
CMD ["sh", "start.sh"]
