from pydantic import model_validator
from pydantic_settings import BaseSettings

JWT_SECRET_BAWAAN = "kunci-pengembangan-jangan-dipakai-di-produksi"


class Settings(BaseSettings):
    """Konfigurasi dibaca dari environment variable (diisi docker-compose)."""

    # "development" atau "production".
    app_env: str = "development"

    database_url: str = "mysql+pymysql://pos:rahasia_pos@localhost:3307/pos"

    # JWT: kunci rahasia WAJIB diganti lewat .env (JWT_SECRET).
    jwt_secret: str = JWT_SECRET_BAWAAN
    jwt_algoritma: str = "HS256"
    access_token_menit: int = 15
    refresh_token_hari: int = 7

    # Token untuk panggilan dari panel admin ke endpoint /internal/*.
    internal_token: str = ""

    # Folder penyimpanan bersama foto produk (disk public panel, di-mount read-only).
    # Isinya disajikan di path /media; produk.foto berisi path relatif di folder ini.
    media_dir: str = "/media"

    # Asal (origin) yang boleh memanggil API dari browser, dipisah koma.
    cors_origins: str = ""

    @property
    def produksi(self) -> bool:
        return self.app_env == "production"

    @model_validator(mode="after")
    def cek_produksi(self):
        if self.produksi and (self.jwt_secret == JWT_SECRET_BAWAAN or len(self.jwt_secret) < 32):
            raise ValueError("JWT_SECRET wajib diganti (minimal 32 karakter) di produksi")
        return self


settings = Settings()
