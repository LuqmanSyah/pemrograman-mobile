"""Tes skrip impor data historis (US-30, PRD 7, UAT-09)."""

from datetime import date, datetime

import pytest
from sqlalchemy import func, select

from app.models import (
    Kategori,
    MetodeBayar,
    PergerakanStok,
    Peran,
    Produk,
    StatusTransaksi,
    SumberTransaksi,
    Transaksi,
    TransaksiItem,
    User,
)
from scripts.impor_dataset import (
    ALASAN_HARGA,
    ALASAN_JUMLAH,
    ALASAN_NAMA,
    EMAIL_AKUN_SISTEM,
    NAMA_KATEGORI,
    hitung_geser_hari,
    impor,
    ke_rupiah,
    main,
)

# Contoh kecil dengan format yang sama dengan "Bakery sales.csv".
# 2022-09-30 adalah hari Jumat.
CSV_CONTOH = """\
,date,time,ticket_number,article,Quantity,unit_price
0,2022-09-29,08:38,150040.0,BAGUETTE,1.0,"0,90 €"
1,2022-09-29,08:38,150040.0,PAIN AU CHOCOLAT,3.0,"1,20 €"
2,2022-09-29,08:40,150040.0,BAGUETTE,2.0,"0,90 €"
3,2022-09-29,09:14,150041.0,PAIN AU CHOCOLAT,2.0,"1,20 €"
4,2022-09-29,09:15,150042.0,BAGUETTE,-1.0,"0,90 €"
5,2022-09-30,10:00,150043.0,.,1.0,"0,00 €"
6,2022-09-30,10:05,150044.0,  ,1.0,"1,00 €"
7,2022-09-30,10:10,150045.0,DIVERS PATISSERIE,1.0,"0,00 €"
8,2022-09-30,11:00,150046.0,BAGUETTE,1.0,"0,95 €"
9,2022-09-30,11:02,150046.0,CROISSANT,0.0,"1,10 €"
"""


@pytest.fixture
def csv_contoh(tmp_path):
    path = tmp_path / "Bakery sales.csv"
    path.write_text(CSV_CONTOH, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("teks", "rupiah"),
    [
        ("0,90 €", 15_500),  # 15.300 -> 15.500
        ("1,20 €", 20_500),  # 20.400 -> 20.500
        ("0,15 €", 2_500),  # 2.550 -> 2.500
        ("1,25 €", 21_500),  # 21.250 tepat di tengah -> ke atas
        ("60,00 €", 1_020_000),
        ("0,00 €", 0),
    ],
)
def test_ke_rupiah(teks, rupiah):
    assert ke_rupiah(teks) == rupiah


def test_ke_rupiah_menolak_teks_bukan_harga():
    with pytest.raises(ValueError):
        ke_rupiah("gratis")


def test_geser_tanggal_kelipatan_7_dan_sebelum_tanggal_impor():
    terakhir = date(2022, 9, 30)  # Jumat
    geser = hitung_geser_hari(terakhir, date(2026, 12, 13))
    assert geser % 7 == 0
    hasil = date.fromordinal(terakhir.toordinal() + geser)
    assert hasil == date(2026, 12, 11)  # Jumat terdekat sebelum 13 Des 2026
    assert hasil.isoweekday() == terakhir.isoweekday()
    # Tepat 7 hari setelahnya: tanggal terakhir + 7 tidak lagi "sebelum".
    assert hitung_geser_hari(terakhir, date(2022, 10, 7)) == 0
    assert hitung_geser_hari(terakhir, date(2022, 10, 8)) == 7
    # Tanggal impor lebih awal dari dataset: tidak digeser mundur.
    assert hitung_geser_hari(terakhir, date(2020, 1, 1)) == 0


def test_impor_membuat_data_sesuai_aturan(buat_sesi, csv_contoh):
    with buat_sesi() as db:
        r = impor(db, csv_contoh, date(2026, 12, 13))
        db.commit()

    assert r.dibaca == 10
    assert r.valid == 5
    assert r.dibuang == {ALASAN_NAMA: 2, ALASAN_JUMLAH: 2, ALASAN_HARGA: 1}
    assert r.geser_hari == 1533
    assert (r.tanggal_mulai, r.tanggal_akhir) == (date(2026, 12, 10), date(2026, 12, 11))
    assert (r.produk_dibuat, r.transaksi_dibuat, r.item_dibuat) == (2, 3, 4)
    assert r.akun_sistem_dibuat and r.kategori_dibuat
    assert "Baris dibuang" in r.teks()

    with buat_sesi() as db:
        akun = db.scalar(select(User).where(User.email == EMAIL_AKUN_SISTEM))
        assert akun.nama == "Data Historis"
        assert akun.peran == Peran.sistem
        assert akun.aktif is False

        kategori = db.scalar(select(Kategori).where(Kategori.nama == NAMA_KATEGORI))
        produk = {p.nama: p for p in db.scalars(select(Produk))}
        assert set(produk) == {"BAGUETTE", "PAIN AU CHOCOLAT"}
        for p in produk.values():
            assert p.kategori_id == kategori.id
            assert p.umur_simpan_hari == 1
            assert p.stok == 0
        # Harga dari transaksi terakhir: BAGUETTE terakhir 0,95 € -> 16.000.
        assert produk["BAGUETTE"].harga == 16_000
        assert produk["PAIN AU CHOCOLAT"].harga == 20_500

        trx = db.scalar(select(Transaksi).where(Transaksi.nomor == "IMP-150040"))
        assert trx.kasir_id == akun.id
        assert trx.status == StatusTransaksi.lunas
        assert trx.metode == MetodeBayar.tunai
        assert trx.sumber == SumberTransaksi.impor
        # Waktu dari baris paling awal, digeser 1533 hari (219 minggu).
        assert trx.waktu == datetime(2026, 12, 10, 8, 38)
        # BAGUETTE dua baris (1 + 2) digabung menjadi satu item.
        item = {i.produk.nama: i for i in trx.item}
        assert (item["BAGUETTE"].jumlah, item["BAGUETTE"].harga) == (3, 15_500)
        assert item["BAGUETTE"].subtotal == 46_500
        assert item["PAIN AU CHOCOLAT"].jumlah == 3
        assert trx.total == 46_500 + 61_500

        # Impor tidak membuat pergerakan stok (PRD 7).
        assert db.scalar(select(func.count()).select_from(PergerakanStok)) == 0


def test_impor_dua_kali_tidak_membuat_data_ganda(buat_sesi, csv_contoh):
    """UAT-09."""
    with buat_sesi() as db:
        impor(db, csv_contoh, date(2026, 12, 13))
        db.commit()
    with buat_sesi() as db:
        r = impor(db, csv_contoh, date(2026, 12, 20))
        db.commit()

    assert (r.produk_dibuat, r.transaksi_dibuat, r.item_dibuat) == (0, 0, 0)
    assert r.transaksi_dilewati == 3
    assert not r.akun_sistem_dibuat and not r.kategori_dibuat

    with buat_sesi() as db:
        assert db.scalar(select(func.count()).select_from(Transaksi)) == 3
        assert db.scalar(select(func.count()).select_from(TransaksiItem)) == 4
        assert db.scalar(select(func.count()).select_from(Produk)) == 2
        assert db.scalar(select(func.count()).select_from(User)) == 1
        assert db.scalar(select(func.count()).select_from(Kategori)) == 1


def test_impor_ulang_tidak_menghidupkan_produk_yang_diganti_nama(buat_sesi, csv_contoh):
    with buat_sesi() as db:
        impor(db, csv_contoh, date(2026, 12, 13))
        db.commit()
    with buat_sesi() as db:
        produk = db.scalar(select(Produk).where(Produk.nama == "BAGUETTE"))
        produk.nama = "Baguette"
        db.commit()
    with buat_sesi() as db:
        r = impor(db, csv_contoh, date(2026, 12, 13))
        db.commit()
    assert r.produk_dibuat == 0
    with buat_sesi() as db:
        assert db.scalar(select(func.count()).select_from(Produk)) == 2


def test_impor_melanjutkan_tiket_yang_belum_ada(buat_sesi, csv_contoh, tmp_path):
    sebagian = tmp_path / "sebagian.csv"
    sebagian.write_text("\n".join(CSV_CONTOH.splitlines()[:4]) + "\n", encoding="utf-8")
    with buat_sesi() as db:
        assert impor(db, sebagian, date(2026, 12, 13)).transaksi_dibuat == 1
        db.commit()
    with buat_sesi() as db:
        r = impor(db, csv_contoh, date(2026, 12, 13))
        db.commit()
    assert (r.transaksi_dibuat, r.transaksi_dilewati) == (2, 1)


def test_cli_berkas_tidak_ada(tmp_path, capsys):
    assert main([str(tmp_path / "tidak-ada.csv")]) == 1
    assert "tidak ditemukan" in capsys.readouterr().err
