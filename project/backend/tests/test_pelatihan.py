"""Antrean dan worker pelatihan (US-24, PRD 5.10, DESAIN-TEKNIS 6.4).

Pelatihan dijalankan sungguhan dengan data sintetis di SQLite. Agar cepat,
kandidat parameter dikurangi menjadi satu dan jumlah pohon dibatasi.
"""

from datetime import date, datetime, time, timedelta

import numpy as np
import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.layanan import data_latih, pelatihan
from app.ml import model as ml_model
from app.ml import pelatihan as ml_pelatihan
from app.models import (
    Kategori,
    MetodeBayar,
    MetodePrediksi,
    ModelVersi,
    PemicuPelatihan,
    Peran,
    Prediksi,
    Produk,
    StatusPelatihan,
    StatusTransaksi,
    SumberTransaksi,
    Transaksi,
    TransaksiItem,
    User,
)
from app.worker import Worker

AKHIR_DATA = date(2026, 12, 11)  # Jumat, sama dengan data impor
SENIN = date(2026, 12, 14)


@pytest.fixture(autouse=True)
def pelatihan_cepat(monkeypatch, tmp_path):
    from app.config import settings

    monkeypatch.setattr(ml_model, "KANDIDAT", [{"objective": "poisson", "num_leaves": 7}])
    monkeypatch.setattr(ml_model, "POHON_MAKS", 150)
    monkeypatch.setattr(ml_model, "SABAR", 20)
    monkeypatch.setattr(settings, "artifacts_dir", str(tmp_path))
    return tmp_path


def _isi_data(db, hari: int = 170, akhir: date = AKHIR_DATA, seed: int = 3) -> dict[str, Produk]:
    """Penjualan harian sintetis dengan pola mingguan, dua transaksi per hari
    (pagi dan sore, membentuk profil jam)."""
    rng = np.random.default_rng(seed)
    kat = Kategori(nama="Roti", urutan=1)
    db.add(kat)
    db.flush()
    produk = {
        n: Produk(nama=n, kategori_id=kat.id, harga=h, stok=0)
        for n, h in [("Croissant", 20_000), ("Baguette", 15_000), ("Kue musiman", 50_000)]
    }
    db.add_all(produk.values())
    kasir = User(nama="Data Historis", email="data-historis@roti.test", password_hash="x", peran=Peran.sistem, aktif=False)
    db.add(kasir)
    db.flush()
    pola = [1.0, 0.9, 0.8, 1.0, 1.2, 1.8, 1.5]
    nomor = 0
    for i in range(hari):
        t = akhir - timedelta(days=hari - 1 - i)
        m = pola[t.weekday()]
        for jam, porsi in ((9, 0.6), (16, 0.4)):
            isi = {
                produk["Croissant"]: rng.poisson(40 * m * porsi),
                produk["Baguette"]: rng.poisson(25 * m * porsi),
            }
            if rng.random() < 0.1:
                isi[produk["Kue musiman"]] = 1
            isi = {p: int(j) for p, j in isi.items() if j > 0}
            if not isi:
                continue
            nomor += 1
            total = sum(p.harga * j for p, j in isi.items())
            trx = Transaksi(
                nomor=f"IMP-{nomor}", kasir_id=kasir.id, waktu=datetime.combine(t, time(jam)), total=total,
                metode=MetodeBayar.tunai, status=StatusTransaksi.lunas, uang_diterima=total, sumber=SumberTransaksi.impor,
            )
            db.add(trx)
            db.flush()
            db.add_all(TransaksiItem(transaksi_id=trx.id, produk_id=p.id, jumlah=j, harga=p.harga, subtotal=p.harga * j) for p, j in isi.items())
    db.commit()
    return produk


def _transaksi_uji(db, produk: Produk) -> None:
    """Transaksi buatan pengujian setelah data impor berakhir (seperti M3-M4)."""
    rina = User(nama="Rina", email="rina@roti.test", password_hash="x", peran=Peran.kasir)
    uji = User(nama="Kasir Uji M5", email="kasir-uji-m5@roti.test", password_hash="x", peran=Peran.kasir)
    db.add_all([rina, uji])
    db.flush()
    for nomor, kasir, t in [
        ("UJI-20261213230109", rina, datetime(2026, 12, 13, 23, 1)),
        ("TRX-20261212-0001", uji, datetime(2026, 12, 12, 10)),
        ("TRX-20261212-0002", rina, datetime(2026, 12, 12, 11)),  # tersaring DATA_LATIH_APLIKASI_MULAI
    ]:
        trx = Transaksi(
            nomor=nomor, kasir_id=kasir.id, waktu=t, total=produk.harga * 3, metode=MetodeBayar.tunai,
            status=StatusTransaksi.lunas, uang_diterima=produk.harga * 3, sumber=SumberTransaksi.aplikasi,
        )
        db.add(trx)
        db.flush()
        db.add(TransaksiItem(transaksi_id=trx.id, produk_id=produk.id, jumlah=3, harga=produk.harga, subtotal=produk.harga * 3))
    db.commit()


def _latih(buat_sesi, sekarang: datetime, **kw) -> ModelVersi:
    with buat_sesi() as db:
        pelatihan.antrekan(db, PemicuPelatihan.manual, "Admin Uji", sekarang)
        mv = pelatihan.ambil_antrean(db, sekarang)
        return ml_pelatihan.jalankan(db, mv, sekarang, latih_ulang_setiap=14, **kw)


# ----- Antrean -----


def test_hanya_satu_pelatihan_antre_atau_berjalan(buat_sesi):
    with buat_sesi() as db:
        mv = pelatihan.antrekan(db, PemicuPelatihan.manual, "Admin")
        with pytest.raises(pelatihan.PelatihanSedangBerjalan, match=f"v{mv.id} masih antre"):
            pelatihan.antrekan(db, PemicuPelatihan.terjadwal)
        assert pelatihan.ambil_antrean(db).status == StatusPelatihan.berjalan
        assert pelatihan.ambil_antrean(db) is None  # tidak bisa diambil dua kali
        with pytest.raises(pelatihan.PelatihanSedangBerjalan, match="masih berjalan"):
            pelatihan.antrekan(db, PemicuPelatihan.manual)


def test_basis_data_menolak_dua_baris_antre(buat_sesi):
    """Indeks unik sedang_diproses menjaga aturan walau pemeriksaan dilewati."""
    with buat_sesi() as db:
        db.add(ModelVersi(status=StatusPelatihan.selesai))
        db.add(ModelVersi(status=StatusPelatihan.gagal))
        db.add(ModelVersi(status=StatusPelatihan.antre))
        db.commit()
        db.add(ModelVersi(status=StatusPelatihan.berjalan))
        with pytest.raises(IntegrityError):
            db.commit()


def test_endpoint_latih_202_lalu_409(client, internal_header, buat_sesi):
    assert client.post("/internal/model/latih").status_code == 403
    res = client.post("/internal/model/latih", json={"dipicu_oleh": "Admin"}, headers=internal_header)
    assert res.status_code == 202
    assert (res.json()["status"], res.json()["versi"]) == ("antre", "v1")
    kedua = client.post("/internal/model/latih", headers=internal_header)
    assert kedua.status_code == 409
    assert kedua.json()["detail"] == {
        "pesan": "Pelatihan v1 masih antre. Tunggu sampai selesai.",
        "model_versi_id": res.json()["model_versi_id"],
        "versi": "v1",
    }
    with buat_sesi() as db:
        mv = db.get(ModelVersi, res.json()["model_versi_id"])
        assert (mv.pemicu, mv.dipicu_oleh) == (PemicuPelatihan.manual, "Admin")


def test_nomor_versi_berurutan_walau_id_berlompat(buat_sesi):
    """Label versi memakai `nomor`, bukan id: auto-increment MySQL berlompat
    setelah INSERT yang ditolak atau dibatalkan (revisi 0006)."""
    with buat_sesi() as db:
        db.add(ModelVersi(id=1, status=StatusPelatihan.selesai))
        db.add(ModelVersi(id=17, status=StatusPelatihan.selesai))
        db.commit()
        mv = pelatihan.antrekan(db, PemicuPelatihan.manual)
        assert [m.versi for m in db.scalars(select(ModelVersi).order_by(ModelVersi.id))] == ["v1", "v2", "v3"]
        assert mv.id > 17 and mv.versi == "v3"


def test_pulihkan_pelatihan_terputus(buat_sesi):
    with buat_sesi() as db:
        pelatihan.antrekan(db, PemicuPelatihan.manual)
        pelatihan.ambil_antrean(db)
        assert pelatihan.pulihkan_terputus(db) == 1
        mv = db.scalar(select(ModelVersi))
        assert (mv.status, mv.catatan) == (StatusPelatihan.gagal, "Worker berhenti sebelum pelatihan selesai")
        pelatihan.antrekan(db, PemicuPelatihan.manual)  # antrean bebas lagi


def test_jadwal_harian_dan_kejar_jadwal_terlewat(buat_sesi):
    jam = time(23)
    with buat_sesi() as db:
        # Belum pernah dilatih: jadwal kemarin 23.00 terlewat, langsung dikejar.
        assert pelatihan.perlu_terjadwal(db, datetime(2026, 12, 14, 10), jam)
        pelatihan.antrekan(db, PemicuPelatihan.terjadwal, sekarang=datetime(2026, 12, 14, 10))
        db.execute(ModelVersi.__table__.update().values(status=StatusPelatihan.selesai))
        db.commit()
        assert not pelatihan.perlu_terjadwal(db, datetime(2026, 12, 14, 22, 59), jam)
        assert pelatihan.perlu_terjadwal(db, datetime(2026, 12, 14, 23, 0), jam)


def test_worker_mengantrekan_jadwal_sekali(buat_sesi):
    w = Worker(session_factory=buat_sesi, sekarang=lambda: datetime(2026, 12, 14, 23, 0, 5))
    with buat_sesi() as db:
        w.cek_jadwal(db)
        w.cek_jadwal(db)
        baris = db.scalars(select(ModelVersi)).all()
    assert [(m.pemicu, m.status, m.dipicu_oleh) for m in baris] == [
        (PemicuPelatihan.terjadwal, StatusPelatihan.antre, "Jadwal harian")
    ]


# ----- Saringan data latih -----


def test_saringan_transaksi_uji(buat_sesi):
    from app.ml.data import muat_penjualan

    with buat_sesi() as db:
        produk = _isi_data(db, hari=10)
        _transaksi_uji(db, produk["Croissant"])
        tanpa = data_latih.hitung_tersaring(db)
        dengan = data_latih.hitung_tersaring(db, date(2026, 12, 13))
        jual = muat_penjualan(db.connection(), mulai_aplikasi=date(2026, 12, 13))
    assert (tanpa.nomor_uji, tanpa.akun_uji, tanpa.aplikasi_sebelum_mulai) == (1, 1, 0)
    assert (dengan.nomor_uji, dengan.akun_uji, dengan.aplikasi_sebelum_mulai, dengan.total) == (1, 1, 1, 3)
    assert jual["tanggal"].max().date() == AKHIR_DATA
    assert "1 bernomor UJI-, 1 dari akun uji, 1 transaksi aplikasi" in dengan.ke_teks(date(2026, 12, 13))


# ----- Pelatihan lengkap -----


def test_pelatihan_mengaktifkan_model_dan_menyimpan_prediksi(buat_sesi, pelatihan_cepat):
    with buat_sesi() as db:
        produk = _isi_data(db)
        _transaksi_uji(db, produk["Croissant"])

    # Senin pukul 10: hari ini belum selesai, jadi data latih sampai kemarin
    # dan prediksi dimulai hari ini.
    mv = _latih(buat_sesi, datetime.combine(SENIN, time(10)), mulai_aplikasi=date(2026, 12, 13))

    assert mv.status == StatusPelatihan.selesai, mv.catatan
    assert mv.aktif
    assert mv.data_sampai == AKHIR_DATA  # transaksi uji 12-13 Des tersaring
    assert mv.path_berkas == f"model_v{mv.id}.joblib"
    assert (pelatihan_cepat / mv.path_berkas).exists()
    assert mv.catatan.startswith("Lolos uji dan diaktifkan: WAPE model")
    assert "2 hari tanpa transaksi sebelum tanggal prediksi dianggap tutup" in mv.catatan
    assert "1 bernomor UJI-, 1 dari akun uji, 1 transaksi aplikasi" in mv.catatan
    m = mv.metrik
    assert m["tersaring"] == {"nomor_uji": 1, "akun_uji": 1, "aplikasi_sebelum_mulai": 1, "data_latih_aplikasi_mulai": "2026-12-13"}
    assert m["ks1"]["tercapai"] in (True, False) and m["ks2"]["ringkasan"]["model"]["rp_total"] >= 0
    assert m["durasi_detik"] < 600  # PRD 5.10
    assert m["prediksi_mulai"] == "2026-12-14"
    assert set(m["sigma"][str(produk["Croissant"].id)]) >= {"model", "seasonal_naive", "rata_rata_7"}

    with buat_sesi() as db:
        rows = db.scalars(select(Prediksi).order_by(Prediksi.tanggal, Prediksi.produk_id)).all()
    tanggal = sorted({r.tanggal for r in rows})
    assert tanggal == [SENIN + timedelta(days=i) for i in range(7)]
    croissant = [r for r in rows if r.produk_id == produk["Croissant"].id]
    assert all(r.metode == MetodePrediksi.model and r.model_versi_id == mv.id for r in croissant)
    assert croissant[0].simpangan_galat == pytest.approx(m["sigma"][str(produk["Croissant"].id)]["model"])
    # Produk jarang laku memakai pembanding.
    kue = [r for r in rows if r.produk_id == produk["Kue musiman"].id]
    assert kue and all(r.metode != MetodePrediksi.model for r in kue)


def test_pelatihan_setelah_toko_tutup_memakai_data_hari_ini(buat_sesi):
    with buat_sesi() as db:
        _isi_data(db, akhir=SENIN)
    mv = _latih(buat_sesi, datetime.combine(SENIN, time(23)))
    assert mv.data_sampai == SENIN
    assert mv.metrik["prediksi_mulai"] == "2026-12-15"
    assert "tanpa transaksi" not in mv.catatan


def test_model_lebih_buruk_tidak_diaktifkan(buat_sesi, monkeypatch):
    """US-24 KP 3: model lama tetap aktif, alasan dicatat, prediksi dihitung
    ulang dengan model lama."""
    with buat_sesi() as db:
        _isi_data(db)
    pertama = _latih(buat_sesi, datetime.combine(SENIN, time(10)))
    assert pertama.aktif

    asli = ml_pelatihan.evaluasi

    def evaluasi_buruk(*a, **kw):
        h = asli(*a, **kw)
        h.ks1 = {**h.ks1, "wape_model": h.ks1["wape_pembanding_terbaik"] + 0.05, "perbaikan": -0.1, "tercapai": False}
        return h

    monkeypatch.setattr(ml_pelatihan, "evaluasi", evaluasi_buruk)
    kedua = _latih(buat_sesi, datetime.combine(SENIN, time(11)))

    assert kedua.status == StatusPelatihan.selesai
    assert not kedua.aktif
    assert kedua.catatan.startswith("Tidak diaktifkan: WAPE model")
    assert f"model {pertama.versi} tetap dipakai" in kedua.catatan
    with buat_sesi() as db:
        aktif = db.scalars(select(ModelVersi.id).where(ModelVersi.aktif.is_(True))).all()
        model_rows = db.scalars(select(Prediksi).where(Prediksi.metode == MetodePrediksi.model)).all()
    assert aktif == [pertama.id]
    assert model_rows and {r.model_versi_id for r in model_rows} == {pertama.id}


def test_model_pertama_lebih_buruk_semua_produk_memakai_pembanding(buat_sesi, monkeypatch):
    with buat_sesi() as db:
        _isi_data(db)
    asli = ml_pelatihan.evaluasi

    def evaluasi_buruk(*a, **kw):
        h = asli(*a, **kw)
        h.ks1 = {**h.ks1, "wape_model": 9.9}
        return h

    monkeypatch.setattr(ml_pelatihan, "evaluasi", evaluasi_buruk)
    mv = _latih(buat_sesi, datetime.combine(SENIN, time(10)))
    assert not mv.aktif and "semua produk memakai pembanding" in mv.catatan
    with buat_sesi() as db:
        metode = set(db.scalars(select(Prediksi.metode)).all())
        versi = set(db.scalars(select(Prediksi.model_versi_id)).all())
    assert MetodePrediksi.model not in metode and versi == {None}


def test_data_kurang_dicatat_gagal(buat_sesi):
    with buat_sesi() as db:
        _isi_data(db, hari=60)
    mv = _latih(buat_sesi, datetime.combine(SENIN, time(10)))
    assert mv.status == StatusPelatihan.gagal
    assert mv.catatan.startswith("Data latih belum cukup: 60 hari buka")


def test_galat_pelatihan_dicatat_gagal(buat_sesi, monkeypatch):
    with buat_sesi() as db:
        _isi_data(db)

    def rusak(*a, **kw):
        raise RuntimeError("disk penuh")

    monkeypatch.setattr(ml_pelatihan, "evaluasi", rusak)
    mv = _latih(buat_sesi, datetime.combine(SENIN, time(10)))
    assert (mv.status, mv.catatan) == (StatusPelatihan.gagal, "Gagal: RuntimeError: disk penuh")
    with buat_sesi() as db:
        assert db.scalar(select(func.count()).select_from(ModelVersi).where(ModelVersi.sedang_diproses.is_not(None))) == 0


def test_worker_menjalankan_antrean_dari_panel(buat_sesi, client, internal_header):
    """Alur US-24 KP 2: panel mengantrekan, worker mengambil dan melatih."""
    with buat_sesi() as db:
        _isi_data(db)
    sekarang = datetime.combine(SENIN, time(10))
    w = Worker(session_factory=buat_sesi, sekarang=lambda: sekarang)
    with buat_sesi() as db:  # jadwal kemarin sudah dipenuhi pelatihan lain
        db.add(ModelVersi(status=StatusPelatihan.selesai, created_at=sekarang - timedelta(hours=1)))
        db.commit()
    res = client.post("/internal/model/latih", json={"dipicu_oleh": "Admin"}, headers=internal_header)
    assert res.status_code == 202

    assert w.putaran() is True
    assert w.putaran() is False
    with buat_sesi() as db:
        mv = db.get(ModelVersi, res.json()["model_versi_id"])
    assert mv.status == StatusPelatihan.selesai and mv.aktif, mv.catatan


def test_upsert_mempertahankan_id_dan_membuang_hari_tutup(buat_sesi):
    from app.models import Pengaturan

    waktu = datetime.combine(SENIN, time(10))
    with buat_sesi() as db:
        _isi_data(db)
    pertama = _latih(buat_sesi, waktu)
    assert pertama.aktif
    with buat_sesi() as db:
        ids = {(p.produk_id, p.tanggal): p.id for p in db.scalars(select(Prediksi))}
        db.add(Pengaturan(id=1, hari_tutup=[3]))
        db.commit()
    kedua = _latih(buat_sesi, waktu + timedelta(hours=1))
    assert kedua.aktif
    with buat_sesi() as db:
        rows = db.scalars(select(Prediksi)).all()
    assert {(p.produk_id, p.tanggal): p.id for p in rows} == {
        k: v for k, v in ids.items() if k[1].isoweekday() != 3
    }
    assert {p.model_versi_id for p in rows} == {kedua.id}
