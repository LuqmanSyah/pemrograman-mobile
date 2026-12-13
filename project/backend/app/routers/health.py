from datetime import datetime

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from ..deps import DbSession

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    responses={503: {"description": "API hidup, tetapi database tidak dapat dihubungi"}},
)
def health(db: DbSession):
    """Pemeriksaan kesehatan layanan dan database (PRD 8.1).

    - 200: API dan database sehat.
    - 503: API hidup, database mati (`database` bernilai `"error"`).
    """
    waktu = datetime.now().isoformat(timespec="seconds")
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:  # noqa: BLE001 - galat apa pun berarti database tidak sehat
        return JSONResponse(
            status_code=503,
            content={
                "status": "error",
                "waktu_server": waktu,
                "database": "error",
                # Baris pertama pesan sudah cukup; sisanya biasanya jejak SQLAlchemy.
                "detail": str(e).splitlines()[0],
            },
        )
    return {"status": "ok", "waktu_server": waktu, "database": "ok"}
