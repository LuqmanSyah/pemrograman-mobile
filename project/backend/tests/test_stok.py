"""Aturan penulisan stok di API (DESAIN-TEKNIS 6.2).

Skenario dibaca dari `admin/tests/Fixtures/skenario-stok.json`, berkas yang
sama dengan yang dijalankan `SkenarioStokTest.php` terhadap LayananStok panel.
Bila aturan di salah satu sisi berubah tanpa yang lain, salah satu tes gagal.
"""

import json
from pathlib import Path

import pytest
from sqlalchemy import select

from app.layanan import stok
from app.models import JenisPenyesuaian, JenisPergerakan, Kategori, PergerakanStok, Produk

BERKAS_SKENARIO = Path(__file__).resolve().parents[2] / "admin/tests/Fixtures/skenario-stok.json"

if BERKAS_SKENARIO.exists():
    SKENARIO = json.loads(BERKAS_SKENARIO.read_text())["skenario"]
else:  # container api hanya me-mount folder backend
    SKENARIO = []


def _perubahan(data: dict, ids: dict[str, int]) -> stok.PerubahanStok:
    return stok.PerubahanStok(
        produk_id=ids.get(data["produk"], 1),
        jenis=JenisPergerakan(data["jenis"]),
        jumlah=data["jumlah"],
        jenis_penyesuaian=JenisPenyesuaian(data["jenis_penyesuaian"])
        if "jenis_penyesuaian" in data
        else None,
        dicatat_oleh="Admin Uji",
        keterangan=data.get("keterangan"),
    )


@pytest.mark.skipif(not SKENARIO, reason="berkas skenario panel tidak terlihat dari sini")
@pytest.mark.parametrize("skenario", SKENARIO, ids=[s["nama"] for s in SKENARIO])
def test_skenario_bersama_dengan_panel(skenario, buat_sesi):
    hasil = skenario["hasil"]
    if hasil.get("galat") == "tidak_valid":
        with pytest.raises(stok.PerubahanTidakValid):
            _perubahan(skenario["perubahan"][0], {})
        return

    with buat_sesi() as db:
        kat = Kategori(nama="Roti")
        db.add(kat)
        db.flush()
        ids = {}
        for kode, awal in skenario["stok_awal"].items():
            p = Produk(nama=f"Produk {kode}", kategori_id=kat.id, harga=1000)
            db.add(p)
            db.flush()
            ids[kode] = p.id
            if awal:
                stok.terapkan(db, [stok.PerubahanStok(p.id, JenisPergerakan.produksi, awal, dicatat_oleh="Penyiap")])
        db.commit()
        baris_awal = {kode: len(_saldo(db, i)) for kode, i in ids.items()}

        perubahan = [_perubahan(d, ids) for d in skenario["perubahan"]]
        if hasil.get("galat") == "stok_tidak_cukup":
            with pytest.raises(stok.StokTidakCukup) as e:
                stok.terapkan(db, perubahan)
            db.rollback()
            # Panel menyebut produk pertama yang kurang; API menyebut semuanya.
            pertama = e.value.kekurangan[0]
            assert pertama.produk_id == ids[hasil["produk"]]
            assert pertama.stok == hasil["stok_tersisa"]
            assert pertama.diminta == hasil["diminta"]
        else:
            stok.terapkan(db, perubahan)
            db.commit()

        for kode, i in ids.items():
            assert db.get(Produk, i).stok == hasil["stok"][kode]
            saldo = _saldo(db, i)
            assert saldo[baris_awal[kode] :] == hasil.get("saldo", {}).get(kode, [])
            # KS-3: saldo terakhir kartu stok sama dengan stok produk.
            assert (saldo[-1] if saldo else 0) == hasil["stok"][kode]


def _saldo(db, produk_id) -> list[int]:
    db.expire_all()
    return list(
        db.scalars(
            select(PergerakanStok.saldo).where(PergerakanStok.produk_id == produk_id).order_by(PergerakanStok.id)
        ).all()
    )


def test_api_menyebut_semua_produk_yang_kurang(buat_sesi, buat_produk):
    a = buat_produk("A", stok=1)
    b = buat_produk("B", stok=0)
    with buat_sesi() as db, pytest.raises(stok.StokTidakCukup) as e:
        stok.terapkan(
            db,
            [
                stok.PerubahanStok(a.id, JenisPergerakan.penjualan, -2),
                stok.PerubahanStok(b.id, JenisPergerakan.penjualan, -1),
            ],
        )
    assert [(k.nama, k.stok, k.diminta) for k in e.value.kekurangan] == [("A", 1, 2), ("B", 0, 1)]
    assert str(e.value) == "Stok tidak cukup: A (tersisa 1), B (habis)"


def test_produk_yang_tidak_ada(buat_sesi, buat_produk):
    a = buat_produk("A")
    with buat_sesi() as db, pytest.raises(stok.ProdukTidakDitemukan) as e:
        stok.terapkan(
            db,
            [
                stok.PerubahanStok(a.id, JenisPergerakan.produksi, 1),
                stok.PerubahanStok(999, JenisPergerakan.produksi, 1),
            ],
        )
    assert e.value.ids == [999]


def test_berkas_skenario_terbaca_dari_laptop():
    # Penjaga: pytest di laptop harus menjalankan skenario bersama, bukan
    # melewatinya diam-diam.
    if not Path("/code").exists():
        assert len(SKENARIO) >= 20
