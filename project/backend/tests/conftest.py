"""Fixture bersama.

Tes memakai SQLite di memori (bukan MySQL) agar cepat dan tidak menyentuh
data di container. Dependency `get_db` diganti lewat `dependency_overrides`,
sehingga kode endpoint yang diuji sama persis dengan yang berjalan di server.
Perilaku khusus MySQL (CHECK, ENUM, migrasi) diuji terpisah dengan
`alembic upgrade head && alembic check` di container.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  (mendaftarkan tabel ke Base.metadata)
from app.database import Base, get_db
from app.main import app
from app.models import Peran, User
from app.security import hash_password

PASSWORD = "Rahasia123"


@pytest.fixture
def buat_sesi():
    """Pabrik session ke database SQLite baru untuk setiap tes."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        # Satu koneksi bersama: database di memori hilang bila koneksinya ditutup.
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def get_db_uji(buat_sesi):
    def _get_db():
        db = buat_sesi()
        try:
            yield db
        finally:
            db.close()

    return _get_db


@pytest.fixture
def client(get_db_uji):
    app.dependency_overrides[get_db] = get_db_uji
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def buat_user(buat_sesi):
    """Membuat akun langsung di database, seperti yang dilakukan admin dari panel."""

    def _buat(
        email: str,
        peran: Peran = Peran.kasir,
        *,
        password: str = PASSWORD,
        password_hash: str | None = None,
        aktif: bool = True,
    ) -> User:
        with buat_sesi() as db:
            user = User(
                nama=email.split("@")[0].title(),
                email=email,
                password_hash=password_hash or hash_password(password),
                peran=peran,
                aktif=aktif,
            )
            db.add(user)
            db.commit()
            return user

    return _buat


@pytest.fixture
def ubah_user(buat_sesi):
    """Mengubah kolom akun, seperti admin mengedit akun dari panel."""

    def _ubah(user_id: int, **kolom) -> None:
        with buat_sesi() as db:
            user = db.get(User, user_id)
            for k, v in kolom.items():
                setattr(user, k, v)
            db.commit()

    return _ubah


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def masuk(client, email: str, password: str = PASSWORD):
    # Form, bukan JSON (standar OAuth2 password flow).
    return client.post("/auth/login", data={"username": email, "password": password})


@pytest.fixture
def kasir(client, buat_user):
    user = buat_user("kasir@roti.test", Peran.kasir)
    token = masuk(client, user.email).json()
    return {**token, "user": user, "header": bearer(token["access_token"])}


@pytest.fixture
def pemilik(client, buat_user):
    user = buat_user("pemilik@roti.test", Peran.pemilik)
    token = masuk(client, user.email).json()
    return {**token, "user": user, "header": bearer(token["access_token"])}


# ---------------------------------------------------------------------------
# Data master dan stok (M4)
# ---------------------------------------------------------------------------


@pytest.fixture
def buat_produk(buat_sesi):
    """Membuat produk (dan kategorinya bila perlu). Stok awal dicatat sebagai
    produksi lewat layanan stok, sehingga kartu stok selalu sesuai (KS-3)."""
    from app.layanan import stok as layanan_stok
    from app.models import JenisPergerakan, Kategori, Produk

    nomor = iter(range(1, 1000))

    def _buat(
        nama: str | None = None,
        *,
        harga: int = 15000,
        stok: int = 0,
        kategori: str = "Roti",
        aktif: bool = True,
        kategori_aktif: bool = True,
        foto: str | None = None,
        urutan_kategori: int = 1,
        umur_simpan: int = 1,
    ) -> Produk:
        with buat_sesi() as db:
            kat = db.query(Kategori).filter_by(nama=kategori).one_or_none()
            if kat is None:
                kat = Kategori(nama=kategori, urutan=urutan_kategori, aktif=kategori_aktif)
                db.add(kat)
                db.flush()
            p = Produk(
                nama=nama or f"Produk {next(nomor)}",
                kategori_id=kat.id,
                harga=harga,
                foto=foto,
                aktif=aktif,
                umur_simpan_hari=umur_simpan,
            )
            db.add(p)
            db.flush()
            if stok:
                layanan_stok.terapkan(
                    db,
                    [layanan_stok.PerubahanStok(p.id, JenisPergerakan.produksi, stok, dicatat_oleh="Penyiap Uji")],
                )
            db.commit()
            return p

    return _buat


# ---------------------------------------------------------------------------
# Transaksi langsung di basis data (M5: dashboard, laporan, data latih)
# ---------------------------------------------------------------------------


@pytest.fixture
def buat_transaksi(buat_sesi, buat_user):
    """Menyisipkan transaksi lunas apa adanya (tanpa layanan stok), seperti
    transaksi hasil impor. `item`: {produk: jumlah} dengan harga produk."""
    from app.models import MetodeBayar, StatusTransaksi, SumberTransaksi, Transaksi, TransaksiItem

    kasir_bawaan = {}
    nomor = iter(range(1, 10**6))

    def _buat(
        waktu,
        item: dict,
        *,
        kasir: User | None = None,
        nomor_trx: str | None = None,
        status: StatusTransaksi = StatusTransaksi.lunas,
        metode: MetodeBayar = MetodeBayar.tunai,
        sumber: SumberTransaksi = SumberTransaksi.impor,
    ) -> int:
        if kasir is None:
            if "u" not in kasir_bawaan:
                kasir_bawaan["u"] = buat_user("data-historis@roti.test", Peran.kasir)
            kasir = kasir_bawaan["u"]
        with buat_sesi() as db:
            baris = [(p.id, j, p.harga) for p, j in item.items()]
            total = sum(j * h for _, j, h in baris)
            trx = Transaksi(
                nomor=nomor_trx or f"IMP-{next(nomor)}",
                kasir_id=kasir.id,
                waktu=waktu,
                total=total,
                metode=metode,
                status=status,
                uang_diterima=total if metode == MetodeBayar.tunai else None,
                sumber=sumber,
            )
            db.add(trx)
            db.flush()
            for pid, j, h in baris:
                db.add(TransaksiItem(transaksi_id=trx.id, produk_id=pid, jumlah=j, harga=h, subtotal=j * h))
            db.commit()
            return trx.id

    return _buat


@pytest.fixture
def internal_header(monkeypatch):
    """Token internal panel untuk /internal/*."""
    from app.config import settings

    monkeypatch.setattr(settings, "internal_token", "token-internal-uji")
    return {"X-Internal-Token": "token-internal-uji"}


@pytest.fixture
def jam_tetap():
    """Mengganti waktu sekarang API (dependency get_sekarang)."""
    from app.deps import get_sekarang

    def _atur(waktu):
        app.dependency_overrides[get_sekarang] = lambda: waktu

    yield _atur
    app.dependency_overrides.pop(get_sekarang, None)
