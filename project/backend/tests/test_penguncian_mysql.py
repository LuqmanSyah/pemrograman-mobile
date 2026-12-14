"""Uji penguncian dan idempotensi terhadap MySQL compose (UAT-04, UAT-05, NFR-07).

SQLite tidak punya `SELECT ... FOR UPDATE`, jadi uji ini wajib memakai MySQL
(DESAIN-TEKNIS 9). Tes memakai basis data terpisah `pos_uji` di server MySQL
compose yang sama, dibuat ulang dengan `alembic upgrade head`, sehingga data
di basis data `pos` tidak tersentuh. Akses root dibaca dari `MYSQL_ROOT_PASSWORD`
(environment atau `project/.env`). Bila MySQL tidak terjangkau, uji dilewati.

Supaya dua penjualan benar-benar bersamaan, baris produk lebih dulu dikunci
oleh koneksi ketiga. Kedua thread lalu tertahan di `SELECT ... FOR UPDATE`
yang sama; setelah kunci dilepas keduanya berebut, persis seperti dua kasir
yang menekan Selesaikan hampir bersamaan.
"""

import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from itertools import pairwise
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.layanan import pelatihan as layanan_pelatihan
from app.layanan import stok as layanan_stok
from app.layanan import transaksi as layanan
from app.layanan.stok import StokTidakCukup
from app.models import (
    JenisPenyesuaian,
    JenisPergerakan,
    Kategori,
    ModelVersi,
    PemicuPelatihan,
    Peran,
    PergerakanStok,
    Produk,
    StatusPelatihan,
    Transaksi,
    User,
)

pytestmark = pytest.mark.mysql

NAMA_DB = "pos_uji"
TABEL_DOMAIN = ["pergerakan_stok", "transaksi_item", "pembayaran_midtrans", "transaksi", "prediksi", "model_versi", "produk", "kategori", "users"]


def _password_root() -> str | None:
    if pw := os.environ.get("MYSQL_ROOT_PASSWORD"):
        return pw
    env = Path(__file__).resolve().parents[2] / ".env"
    if env.exists():
        for baris in env.read_text().splitlines():
            if baris.startswith("MYSQL_ROOT_PASSWORD="):
                return baris.split("=", 1)[1].strip().strip("\"'")
    return None


@pytest.fixture(scope="module")
def engine():
    pw = _password_root()
    host = os.environ.get("MYSQL_UJI_HOST", "127.0.0.1:3307")
    if not pw:
        pytest.skip("MYSQL_ROOT_PASSWORD tidak tersedia")
    server = create_engine(f"mysql+pymysql://root:{pw}@{host}/", pool_pre_ping=True)
    try:
        with server.connect() as c:
            c.execute(text(f"DROP DATABASE IF EXISTS {NAMA_DB}"))
            c.execute(text(f"CREATE DATABASE {NAMA_DB} CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"))
    except OperationalError as e:
        pytest.skip(f"MySQL compose tidak terjangkau di {host}: {e.orig}")
    finally:
        server.dispose()

    url = f"mysql+pymysql://root:{pw}@{host}/{NAMA_DB}"
    _alembic_upgrade(url)
    # Batas tunggu kunci dipendekkan agar tes yang salah gagal cepat, bukan
    # menunggu 50 detik bawaan MySQL.
    eng = create_engine(
        url, pool_size=20, max_overflow=10, connect_args={"init_command": "SET SESSION innodb_lock_wait_timeout = 5"}
    )
    yield eng
    eng.dispose()


def _alembic_upgrade(url: str) -> None:
    """Skema uji dibuat dari revisi Alembic, sama dengan basis data asli."""
    from alembic.config import Config

    from alembic import command
    from app.config import settings

    lama = settings.database_url
    settings.database_url = url
    try:
        cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
        command.upgrade(cfg, "head")
    finally:
        settings.database_url = lama


@pytest.fixture
def Sesi(engine):
    with engine.begin() as c:
        c.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        for t in TABEL_DOMAIN:
            c.execute(text(f"TRUNCATE TABLE {t}"))
        c.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def data(Sesi):
    """Dua kasir dan pembuat produk berstok (stok awal dicatat sebagai produksi)."""
    with Sesi() as db:
        rina = User(nama="Rina Uji", email="rina@uji.test", password_hash="x", peran=Peran.kasir)
        dedi = User(nama="Dedi Uji", email="dedi@uji.test", password_hash="x", peran=Peran.kasir)
        kat = Kategori(nama="Roti", urutan=1)
        db.add_all([rina, dedi, kat])
        db.commit()

    def produk(nama: str, stok: int, harga: int = 15000) -> Produk:
        with Sesi() as db:
            p = Produk(nama=nama, kategori_id=kat.id, harga=harga)
            db.add(p)
            db.flush()
            if stok:
                layanan_stok.terapkan(
                    db, [layanan_stok.PerubahanStok(p.id, JenisPergerakan.produksi, stok, dicatat_oleh="Penyiap")]
                )
            db.commit()
            return p

    return {"rina": rina, "dedi": dedi, "produk": produk}


def jual(Sesi, kasir, item, kunci=None, uang=1_000_000):
    """Satu kasir menekan Selesaikan: satu session (satu koneksi) sendiri."""
    with Sesi() as db:
        trx, baru = layanan.buat_tunai(
            db, kasir, kunci or str(uuid.uuid4()), [layanan.ItemPesanan(p, j) for p, j in item], uang
        )
        return trx.id, trx.nomor, baru


def bersamaan(Sesi, engine, produk_id, *tugas):
    """Menjalankan [tugas] di thread terpisah yang semuanya tertahan di kunci
    baris [produk_id], lalu melepas kuncinya. Mengembalikan hasil atau galat
    tiap tugas, berurutan seperti masukan."""
    ex = ThreadPoolExecutor(len(tugas))
    with engine.connect() as penahan:
        penahan.begin()
        penahan.execute(text("SELECT id FROM produk WHERE id = :id FOR UPDATE"), {"id": produk_id})
        try:
            futures = [ex.submit(t) for t in tugas]
            _tunggu_menunggu_kunci(engine, len(tugas))
        finally:
            penahan.rollback()  # kunci dilepas: semua tugas berebut
    hasil = []
    for f in futures:
        try:
            hasil.append(f.result(timeout=30))
        except Exception as e:  # noqa: BLE001
            hasil.append(e)
    ex.shutdown()
    return hasil


def _tunggu_menunggu_kunci(engine, jumlah: int, batas: float = 10) -> None:
    """Menunggu sampai [jumlah] transaksi tertahan di kunci baris.

    Memakai performance_schema.data_lock_waits, bukan information_schema.innodb_trx:
    isi innodb_trx di-cache dan baru disegarkan bila tidak dibaca selama 0,1 detik.
    """
    akhir = time.monotonic() + batas
    with engine.connect() as c:
        while time.monotonic() < akhir:
            n = c.execute(
                text(
                    "SELECT COUNT(DISTINCT REQUESTING_ENGINE_TRANSACTION_ID) "
                    "FROM performance_schema.data_lock_waits"
                )
            ).scalar_one()
            c.rollback()
            if n >= jumlah:
                return
            time.sleep(0.02)
    raise AssertionError(f"{jumlah} transaksi tidak kunjung menunggu kunci")


def kartu(Sesi, produk_id) -> list[tuple[int, int]]:
    with Sesi() as db:
        return [
            (r.jumlah, r.saldo)
            for r in db.scalars(
                select(PergerakanStok).where(PergerakanStok.produk_id == produk_id).order_by(PergerakanStok.id)
            )
        ]


def stok_produk(Sesi, produk_id) -> int:
    with Sesi() as db:
        return db.get(Produk, produk_id).stok


def jumlah_transaksi(Sesi) -> int:
    with Sesi() as db:
        return len(db.scalars(select(Transaksi.id)).all())


# ---------------------------------------------------------------------------
# UAT-04: dua perangkat menjual unit terakhir hampir bersamaan
# ---------------------------------------------------------------------------


def test_uat04_unit_terakhir_hanya_terjual_sekali(Sesi, engine, data):
    croissant = data["produk"]("Croissant", stok=1)

    a, b = bersamaan(
        Sesi,
        engine,
        croissant.id,
        lambda: jual(Sesi, data["rina"], [(croissant.id, 1)]),
        lambda: jual(Sesi, data["dedi"], [(croissant.id, 1)]),
    )

    berhasil = [h for h in (a, b) if isinstance(h, tuple)]
    ditolak = [h for h in (a, b) if isinstance(h, StokTidakCukup)]
    assert len(berhasil) == 1 and len(ditolak) == 1, (a, b)
    # Ditolak dengan nama produk dan stok terbaru (dibaca setelah kunci).
    assert str(ditolak[0]) == "Stok tidak cukup: Croissant (habis)"
    assert ditolak[0].kekurangan[0].stok == 0
    # Stok tidak negatif dan kartu stok konsisten (KS-3).
    assert stok_produk(Sesi, croissant.id) == 0
    assert kartu(Sesi, croissant.id) == [(1, 1), (-1, 0)]
    assert jumlah_transaksi(Sesi) == 1


def test_banyak_kasir_berebut_stok_terbatas(Sesi, engine, data):
    croissant = data["produk"]("Croissant", stok=5)

    hasil = bersamaan(
        Sesi,
        engine,
        croissant.id,
        *[lambda k=k: jual(Sesi, data["rina" if k % 2 else "dedi"], [(croissant.id, 1)]) for k in range(10)],
    )

    assert sum(isinstance(h, tuple) for h in hasil) == 5
    assert sum(isinstance(h, StokTidakCukup) for h in hasil) == 5
    assert stok_produk(Sesi, croissant.id) == 0
    assert [s for _, s in kartu(Sesi, croissant.id)] == [5, 4, 3, 2, 1, 0]
    assert jumlah_transaksi(Sesi) == 5


def test_keranjang_urutan_berbeda_tidak_deadlock(Sesi, engine, data):
    # Kasir A: [Croissant, Baguette]; kasir B: [Baguette, Croissant]. Kunci
    # terurut id membuat keduanya antre di baris yang sama, bukan saling kunci.
    croissant = data["produk"]("Croissant", stok=100)
    baguette = data["produk"]("Baguette", stok=100)

    for _ in range(10):
        hasil = bersamaan(
            Sesi,
            engine,
            croissant.id,
            lambda: jual(Sesi, data["rina"], [(croissant.id, 1), (baguette.id, 2)]),
            lambda: jual(Sesi, data["dedi"], [(baguette.id, 1), (croissant.id, 2)]),
        )
        assert all(isinstance(h, tuple) for h in hasil), hasil

    assert stok_produk(Sesi, croissant.id) == 100 - 30
    assert stok_produk(Sesi, baguette.id) == 100 - 30
    for p in (croissant, baguette):
        saldo = kartu(Sesi, p.id)
        # Setiap baris kartu stok = saldo sebelumnya + jumlah (rantai utuh).
        for (_, sebelum), (jumlah, sesudah) in pairwise(saldo):
            assert sebelum + jumlah == sesudah


def test_penjualan_bersamaan_dengan_pencatatan_sisa_panel(Sesi, engine, data):
    # Panel mencatat sisa akhir hari saat kasir masih menjual. Penulis stok
    # panel memakai aturan yang sama; di sini ditiru oleh layanan stok API.
    croissant = data["produk"]("Croissant", stok=5)

    def catat_sisa():
        with Sesi() as db:
            db.commit()
            p = layanan_stok.kunci_produk(db, [croissant.id])[croissant.id]
            layanan_stok.terapkan(
                db,
                [
                    layanan_stok.PerubahanStok(
                        croissant.id,
                        JenisPergerakan.penyesuaian,
                        -p.stok,
                        jenis_penyesuaian=JenisPenyesuaian.sisa,
                        dicatat_oleh="Admin Uji",
                        keterangan="Sisa akhir hari",
                    )
                ],
            )
            db.commit()
            return "sisa"

    hasil = bersamaan(Sesi, engine, croissant.id, lambda: jual(Sesi, data["rina"], [(croissant.id, 2)]), catat_sisa)

    assert stok_produk(Sesi, croissant.id) == 0
    assert kartu(Sesi, croissant.id)[-1][1] == 0
    # Urutan mana pun valid: jual dulu (sisa 3) atau sisa dulu (jual ditolak).
    assert hasil[1] == "sisa"
    if isinstance(hasil[0], StokTidakCukup):
        assert kartu(Sesi, croissant.id) == [(5, 5), (-5, 0)]
    else:
        assert kartu(Sesi, croissant.id) == [(5, 5), (-2, 3), (-3, 0)]


def test_check_mysql_menolak_stok_negatif(Sesi, data):
    croissant = data["produk"]("Croissant", stok=1)
    with Sesi() as db, pytest.raises(OperationalError):
        db.execute(text("UPDATE produk SET stok = -1 WHERE id = :id"), {"id": croissant.id})


# ---------------------------------------------------------------------------
# UAT-05: kiriman ulang dengan kunci idempoten yang sama
# ---------------------------------------------------------------------------


def test_uat05_kiriman_ulang_setelah_respons_hilang(Sesi, data):
    # Respons pertama hilang di jaringan; aplikasi mengirim ulang kunci yang sama.
    croissant = data["produk"]("Croissant", stok=10)
    kunci = str(uuid.uuid4())

    pertama = jual(Sesi, data["rina"], [(croissant.id, 3)], kunci)
    kedua = jual(Sesi, data["rina"], [(croissant.id, 3)], kunci)

    assert pertama[2] is True and kedua[2] is False
    assert pertama[:2] == kedua[:2]
    assert jumlah_transaksi(Sesi) == 1
    assert stok_produk(Sesi, croissant.id) == 7


def test_uat05_kiriman_kembar_bersamaan_pada_unit_terakhir(Sesi, engine, data):
    # Dua request dengan kunci sama tiba bersamaan (mis. retry otomatis saat
    # request pertama masih diproses). Yang kedua harus mendapat transaksi
    # yang sama, bukan transaksi baru dan bukan 409 stok habis.
    croissant = data["produk"]("Croissant", stok=1)
    kunci = str(uuid.uuid4())

    a, b = bersamaan(
        Sesi,
        engine,
        croissant.id,
        lambda: jual(Sesi, data["rina"], [(croissant.id, 1)], kunci),
        lambda: jual(Sesi, data["rina"], [(croissant.id, 1)], kunci),
    )

    assert isinstance(a, tuple) and isinstance(b, tuple), (a, b)
    assert a[:2] == b[:2]
    assert {a[2], b[2]} == {True, False}
    assert jumlah_transaksi(Sesi) == 1
    assert stok_produk(Sesi, croissant.id) == 0
    assert kartu(Sesi, croissant.id) == [(1, 1), (-1, 0)]


def test_nomor_trx_dibuat_dari_id_dalam_transaksi_yang_sama(Sesi, data):
    croissant = data["produk"]("Croissant", stok=2)
    trx_id, nomor, _ = jual(Sesi, data["rina"], [(croissant.id, 1)])
    with Sesi() as db:
        trx = db.get(Transaksi, trx_id)
        assert nomor == trx.nomor == f"TRX-{trx.waktu:%Y%m%d}-{trx_id:04d}"
        assert trx.waktu.microsecond == 0



def test_indeks_unik_menolak_dua_antrean_pelatihan(Sesi):
    """Kolom terhitung `sedang_diproses` + indeks unik: paling banyak satu
    baris antre/berjalan, dijamin MySQL meski dua pemicu lolos pengecekan."""
    from datetime import datetime

    from sqlalchemy.exc import IntegrityError

    waktu = datetime(2026, 12, 14, 23, 0)
    with Sesi() as db:
        db.add(ModelVersi(status=StatusPelatihan.antre, pemicu=PemicuPelatihan.terjadwal, created_at=waktu))
        db.commit()
    with Sesi() as db:
        db.add(ModelVersi(status=StatusPelatihan.berjalan, pemicu=PemicuPelatihan.manual, created_at=waktu))
        with pytest.raises(IntegrityError):
            db.commit()
    with Sesi() as db:
        # Baris selesai/gagal tidak ikut indeks (NULL), jadi boleh banyak.
        db.add_all([ModelVersi(status=StatusPelatihan.gagal, created_at=waktu) for _ in range(2)])
        db.add(ModelVersi(status=StatusPelatihan.selesai, created_at=waktu))
        db.commit()
        assert db.scalar(select(text("COUNT(*)")).select_from(ModelVersi)) == 4


def test_dua_pemicu_bersamaan_hanya_satu_antrean(Sesi):
    """Admin menekan Latih ulang tepat saat jadwal harian memicu: satu
    berhasil, yang lain mendapat PelatihanSedangBerjalan (409)."""
    from datetime import datetime

    waktu = datetime(2026, 12, 14, 23, 0)

    def pemicu(jenis):
        def tugas():
            with Sesi() as db:
                return layanan_pelatihan.antrekan(db, jenis, "uji", waktu).id

        return tugas

    ex = ThreadPoolExecutor(8)
    futures = [ex.submit(pemicu(PemicuPelatihan.manual if i % 2 else PemicuPelatihan.terjadwal)) for i in range(8)]
    hasil = []
    for f in futures:
        try:
            hasil.append(f.result(timeout=30))
        except Exception as e:  # noqa: BLE001
            hasil.append(e)
    ex.shutdown()
    berhasil = [h for h in hasil if isinstance(h, int)]
    ditolak = [h for h in hasil if isinstance(h, layanan_pelatihan.PelatihanSedangBerjalan)]
    assert len(berhasil) == 1 and len(ditolak) == 7, hasil
    with Sesi() as db:
        assert db.scalar(select(text("COUNT(*)")).select_from(ModelVersi)) == 1


def test_geser_data_impor_di_mysql(Sesi, data):
    """Ekspresi DATE_ADD skrip geser_data_impor hanya bisa diuji di MySQL."""
    from datetime import date, datetime

    from app.models import MetodeBayar, StatusTransaksi, SumberTransaksi
    from scripts.geser_data_impor import geser

    with Sesi() as db:
        db.add(
            Transaksi(
                nomor="IMP-1", kasir_id=data["rina"].id, waktu=datetime(2026, 12, 11, 17, 40), total=1000,
                metode=MetodeBayar.tunai, status=StatusTransaksi.lunas, sumber=SumberTransaksi.impor,
            )
        )
        db.commit()
    with Sesi() as db:
        assert geser(db, date(2027, 1, 11)).diterapkan
    with Sesi() as db:
        assert db.scalar(select(Transaksi.waktu).where(Transaksi.nomor == "IMP-1")) == datetime(2027, 1, 8, 17, 40)


def test_worker_kedua_tidak_menggagalkan_pelatihan_aktif(Sesi, engine):
    from app.worker import Worker

    with Sesi() as db:
        layanan_pelatihan.antrekan(db, PemicuPelatihan.manual)
        mv = layanan_pelatihan.ambil_antrean(db)
        identitas = mv.id
    with engine.connect() as koneksi:
        assert koneksi.scalar(text("SELECT GET_LOCK(CONCAT(DATABASE(), '.worker'), 0)")) == 1
        try:
            assert not Worker(session_factory=Sesi).putaran()
        finally:
            koneksi.execute(text("SELECT RELEASE_LOCK(CONCAT(DATABASE(), '.worker'))"))
    with Sesi() as db:
        assert db.get(ModelVersi, identitas).status == StatusPelatihan.berjalan
