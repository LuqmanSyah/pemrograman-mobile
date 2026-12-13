from pydantic import BaseModel, ConfigDict, Field

from .models import Peran

# ---------------------------------------------------------------------------
# Pengguna dan autentikasi
# ---------------------------------------------------------------------------


class UserOut(BaseModel):
    """Profil yang boleh dilihat klien. `password_hash` sengaja tidak ada."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nama: str
    email: str
    # Menentukan layar awal dan menu navigasi di aplikasi (US-01 KP 1).
    peran: Peran


class Token(BaseModel):
    access_token: str
    # Dipakai klien untuk meminta pasangan token baru lewat /auth/refresh.
    refresh_token: str
    token_type: str = "bearer"


class RefreshInput(BaseModel):
    refresh_token: str = Field(min_length=1)
