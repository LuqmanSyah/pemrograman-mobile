"""Skrip penggeseran data impor (scripts/geser_data_impor.py, DESAIN-TEKNIS 6.4)."""

from datetime import date, datetime

from sqlalchemy import select

from app.models import Peran, SumberTransaksi, Transaksi
from scripts.geser_data_impor import geser


def _waktu(buat_sesi):
    with buat_sesi() as db:
        return {t.nomor: t.waktu for t in db.scalars(select(Transaksi)).all()}


def test_geser_kelipatan_7_hari_dan_hari_dalam_seminggu_tetap(buat_sesi, buat_produk, buat_transaksi):
    p = buat_produk("Croissant")
    buat_transaksi(datetime(2026, 12, 4, 9, 15), {p: 2}, nomor_trx="IMP-1")
    buat_transaksi(datetime(2026, 12, 11, 17, 40), {p: 1}, nomor_trx="IMP-2")  # Jumat

    with buat_sesi() as db:
        hasil = geser(db, date(2027, 1, 11))  # Senin, hari demo

    assert (hasil.geser_hari, hasil.jumlah_transaksi, hasil.diterapkan) == (28, 2, True)
    assert hasil.akhir_baru == date(2027, 1, 8)  # Jumat terakhir sebelum acuan
    w = _waktu(buat_sesi)
    assert w["IMP-1"] == datetime(2027, 1, 1, 9, 15)
    assert w["IMP-2"] == datetime(2027, 1, 8, 17, 40)
    assert w["IMP-2"].isoweekday() == 5

    # Dijalankan lagi: sudah dekat acuan, tidak digeser lagi.
    with buat_sesi() as db:
        assert geser(db, date(2027, 1, 11)).geser_hari == 0


def test_dry_run_tidak_mengubah_data(buat_sesi, buat_produk, buat_transaksi):
    p = buat_produk("Croissant")
    buat_transaksi(datetime(2026, 12, 11, 8), {p: 1}, nomor_trx="IMP-1")
    with buat_sesi() as db:
        hasil = geser(db, date(2027, 1, 11), terapkan=False)
    assert hasil.geser_hari == 28 and not hasil.diterapkan
    assert _waktu(buat_sesi)["IMP-1"] == datetime(2026, 12, 11, 8)


def test_ditolak_bila_bentrok_dengan_transaksi_aplikasi_data_latih(
    buat_sesi, buat_produk, buat_transaksi, buat_user
):
    p = buat_produk("Croissant")
    buat_transaksi(datetime(2026, 12, 11, 8), {p: 1}, nomor_trx="IMP-1")
    rina = buat_user("rina@roti.test", Peran.kasir)
    uji = buat_user("kasir-uji-m5@roti.test", Peran.kasir)
    buat_transaksi(datetime(2026, 12, 20, 9), {p: 1}, kasir=uji, nomor_trx="TRX-1", sumber=SumberTransaksi.aplikasi)
    buat_transaksi(datetime(2026, 12, 21, 9), {p: 1}, nomor_trx="UJI-1", sumber=SumberTransaksi.aplikasi)

    # Transaksi uji tidak menghalangi.
    with buat_sesi() as db:
        assert geser(db, date(2027, 1, 11), terapkan=False).bentrok == 0

    buat_transaksi(datetime(2026, 12, 22, 9), {p: 1}, kasir=rina, nomor_trx="TRX-2", sumber=SumberTransaksi.aplikasi)
    with buat_sesi() as db:
        hasil = geser(db, date(2027, 1, 11))
    assert hasil.bentrok == 1 and not hasil.diterapkan
    assert _waktu(buat_sesi)["IMP-1"] == datetime(2026, 12, 11, 8)

    with buat_sesi() as db:
        assert geser(db, date(2027, 1, 11), paksa=True).diterapkan
    w = _waktu(buat_sesi)
    assert w["IMP-1"] == datetime(2027, 1, 8, 8)
    assert w["TRX-2"] == datetime(2026, 12, 22, 9)  # transaksi aplikasi tidak ikut digeser


def test_tanpa_data_impor(buat_sesi):
    with buat_sesi() as db:
        assert geser(db, date(2027, 1, 11)).teks() == "Belum ada transaksi impor."
