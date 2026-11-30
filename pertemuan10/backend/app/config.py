from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Konfigurasi dibaca dari environment variable (diisi docker-compose)."""

    database_url: str = "mysql+pymysql://tabungku:rahasia_tabungku@localhost:3307/tabungku"

    # JWT: kunci rahasia WAJIB diganti lewat .env (JWT_SECRET).
    # min_length: kunci HS256 sebaiknya minimal 32 karakter; API menolak
    # menyala bila lebih pendek.
    jwt_secret: str = Field("kunci-pengembangan-jangan-dipakai-di-produksi", min_length=32)
    jwt_algoritma: str = "HS256"
    # Tugas: access token berumur pendek, refresh token berumur panjang.
    access_token_menit: int = 15
    refresh_token_hari: int = 7


settings = Settings()
