from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from .gql import graphql_router
from .layanan.galat import InputTidakValid, TidakDitemukan
from .routers import auth, health, kegiatan, laporan

app = FastAPI(title="TabungKu API", version="0.4.0")


@app.get("/", include_in_schema=False)
def beranda():
    return {"pesan": "Selamat datang di TabungKu API. Dokumentasi: /docs, GraphQL: /graphql"}


# Galat dari app/layanan diubah menjadi respons REST. Bentuknya sama dengan
# HTTPException: {"detail": "..."}. GraphQL menerjemahkannya sendiri (gql/schema.py).
@app.exception_handler(TidakDitemukan)
def _tidak_ditemukan(_: Request, e: TidakDitemukan):
    return JSONResponse({"detail": str(e)}, status_code=status.HTTP_404_NOT_FOUND)


@app.exception_handler(InputTidakValid)
def _input_tidak_valid(_: Request, e: InputTidakValid):
    return JSONResponse({"detail": str(e)}, status_code=status.HTTP_400_BAD_REQUEST)


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(kegiatan.router)
app.include_router(laporan.router)
app.include_router(graphql_router, prefix="/graphql")
