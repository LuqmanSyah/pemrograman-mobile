from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .routers import auth, health, katalog, transaksi

app = FastAPI(
    title="POS API",
    description="Backend sistem POS Toko Roti Senja: REST untuk alur kasir, GraphQL untuk baca.",
    version="0.1.0",
    # Dokumentasi API dimatikan di produksi (NFR-06, modul pertemuan 14).
    docs_url=None if settings.produksi else "/docs",
    redoc_url=None,
    openapi_url=None if settings.produksi else "/openapi.json",
)

# Aplikasi Android tidak terkena CORS; ini hanya bila API dipanggil dari browser.
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(katalog.router)
app.include_router(transaksi.router)

# Foto produk dari penyimpanan bersama panel (DESAIN-TEKNIS 2.2). URL foto =
# <alamat API>/media/<produk.foto>. check_dir=False: di laptop (pytest) folder
# ini tidak ada, dan permintaan cukup dibalas 404.
app.mount("/media", StaticFiles(directory=settings.media_dir, check_dir=False), name="media")
