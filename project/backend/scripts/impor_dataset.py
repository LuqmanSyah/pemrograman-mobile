"""Impor data historis dari dataset French Bakery Daily Sales (US-30, PRD bagian 7).

Pemakaian (dari folder project/):

    docker compose exec api python -m scripts.impor_dataset
    docker compose exec api python -m scripts.impor_dataset "/data/Bakery sales.csv" --tanggal-impor 2026-12-13

Folder project/data/ di-mount read-only ke /data di container api.

Aturan ringkas (rincian di PRD 7):
- Baris dengan nama produk kosong, jumlah <= 0, atau harga 0 dibuang.
- Harga euro x 17.000, dibulatkan ke kelipatan Rp500 terdekat.
- Tanggal digeser maju kelipatan 7 hari sampai tanggal terakhir dataset jatuh
  paling dekat sebelum tanggal impor (hari dalam seminggu tidak berubah).
- Satu ticket_number = satu transaksi `IMP-<ticket>` berstatus lunas, tunai,
  milik akun sistem "Data Historis" yang nonaktif.
- Impor tidak menyentuh stok. Transaksi IMP- yang sudah ada dilewati, sehingga
  perintah ini aman dijalankan ulang (UAT-09).

Skrip hanya memakai pustaka standar dan SQLAlchemy, sehingga dapat dijalankan
di image API tanpa paket ML.
"""

from __future__ import annotations

import argparse
import csv
import secrets
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.models import (
    Kategori,
    MetodeBayar,
    Peran,
    Produk,
    StatusTransaksi,
    SumberTransaksi,
    Transaksi,
    TransaksiItem,
    User,
)
from app.security import hash_password

PATH_BAWAAN = Path("/data/Bakery sales.csv")

KURS_EUR = Decimal(17000)  # faktor tetap, bukan kurs pasar (PRD 7)
KELIPATAN_HARGA = Decimal(500)

NAMA_KATEGORI = "Belum dikategorikan"
NAMA_AKUN_SISTEM = "Data Historis"
EMAIL_AKUN_SISTEM = "data-historis@tokorotisenja.id"
AWALAN_NOMOR = "IMP-"

# Alasan baris dibuang, dalam urutan pemeriksaan.
ALASAN_NAMA = "nama produk kosong"
ALASAN_JUMLAH = "jumlah <= 0"
ALASAN_HARGA = "harga 0"
ALASAN_FORMAT = "format tidak valid"

UKURAN_BATCH = 2000


@dataclass(frozen=True)
class Baris:
    """Satu baris CSV yang lolos pembersihan (tanggal belum digeser)."""

    tiket: int
    waktu: datetime
    nama: str
    jumlah: int
    harga: int  # rupiah


@dataclass
class HasilBaca:
    baris: list[Baris]
    dibaca: int
    dibuang: Counter[str]


@dataclass
class Ringkasan:
    dibaca: int = 0
    valid: int = 0
    dibuang: Counter[str] = field(default_factory=Counter)
    geser_hari: int = 0
    tanggal_mulai: date | None = None  # setelah digeser
    tanggal_akhir: date | None = None
    produk_dibuat: int = 0
    transaksi_dibuat: int = 0
    transaksi_dilewati: int = 0
    item_dibuat: int = 0
    akun_sistem_dibuat: bool = False
    kategori_dibuat: bool = False

    def teks(self) -> str:
        baris = [
            "Ringkasan impor data historis",
            f"  Baris dibaca        : {self.dibaca:>9,}",
            f"  Baris valid         : {self.valid:>9,}",
            f"  Baris dibuang       : {sum(self.dibuang.values()):>9,}",
        ]
        for alasan, n in sorted(self.dibuang.items()):
            baris.append(f"    - {alasan:<18}: {n:>9,}")
        if self.tanggal_mulai:
            baris.append(
                f"  Rentang tanggal     : {self.tanggal_mulai} s.d. {self.tanggal_akhir}"
                f" (digeser {self.geser_hari} hari = {self.geser_hari // 7} minggu)"
            )
        baris += [
            f"  Produk dibuat       : {self.produk_dibuat:>9,}",
            f"  Transaksi dibuat    : {self.transaksi_dibuat:>9,}",
            f"  Item transaksi      : {self.item_dibuat:>9,}",
            f"  Transaksi dilewati  : {self.transaksi_dilewati:>9,} (sudah ada)",
            f"  Akun sistem         : {'dibuat' if self.akun_sistem_dibuat else 'sudah ada'}",
            f"  Kategori bawaan     : {'dibuat' if self.kategori_dibuat else 'sudah ada'}",
        ]
        return "\n".join(baris)


# ---------------------------------------------------------------------------
# Pembersihan
# ---------------------------------------------------------------------------


def ke_rupiah(teks: str) -> int:
    """"0,90 €" -> 15.500. Euro x 17.000, dibulatkan ke kelipatan Rp500 terdekat
    (setengah ke atas). Melempar ValueError bila teks bukan harga."""
    bersih = teks.replace("€", "").replace(" ", "").replace("\xa0", "").strip()
    try:
        euro = Decimal(bersih.replace(",", "."))
    except InvalidOperation as e:
        raise ValueError(f"harga tidak dikenali: {teks!r}") from e
    rupiah = euro * KURS_EUR
    return int((rupiah / KELIPATAN_HARGA).quantize(Decimal(1), ROUND_HALF_UP) * KELIPATAN_HARGA)


def _nama_bermakna(nama: str) -> bool:
    # "." dan sejenisnya dianggap kosong: tidak ada huruf atau angka.
    return any(c.isalnum() for c in nama)


def baca_csv(path: Path) -> HasilBaca:
    """Membaca dan membersihkan CSV. Kolom indeks tanpa nama diabaikan."""
    baris: list[Baris] = []
    dibuang: Counter[str] = Counter()
    dibaca = 0
    with path.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            dibaca += 1
            nama = (r.get("article") or "").strip()
            if not _nama_bermakna(nama):
                dibuang[ALASAN_NAMA] += 1
                continue
            try:
                jumlah_dec = Decimal(r["Quantity"])
                harga = ke_rupiah(r["unit_price"])
                tiket = int(Decimal(r["ticket_number"]))
                waktu = datetime.strptime(f"{r['date']} {r['time']}", "%Y-%m-%d %H:%M")
            except (KeyError, ValueError, InvalidOperation, TypeError):
                dibuang[ALASAN_FORMAT] += 1
                continue
            if jumlah_dec != jumlah_dec.to_integral_value():
                dibuang[ALASAN_FORMAT] += 1
                continue
            if jumlah_dec <= 0:
                dibuang[ALASAN_JUMLAH] += 1
                continue
            if harga <= 0:
                dibuang[ALASAN_HARGA] += 1
                continue
            baris.append(Baris(tiket, waktu, nama, int(jumlah_dec), harga))
    return HasilBaca(baris, dibaca, dibuang)


def hitung_geser_hari(tanggal_terakhir: date, tanggal_impor: date) -> int:
    """Kelipatan 7 hari terbesar yang membuat tanggal terakhir dataset tetap
    sebelum tanggal impor. Hasilnya tidak pernah negatif."""
    selisih = (tanggal_impor - tanggal_terakhir).days
    return max(0, (selisih - 1) // 7) * 7


# ---------------------------------------------------------------------------
# Penulisan ke database
# ---------------------------------------------------------------------------


def _akun_sistem(db: Session) -> tuple[User, bool]:
    akun = db.scalar(select(User).where(User.email == EMAIL_AKUN_SISTEM))
    if akun:
        return akun, False
    akun = User(
        nama=NAMA_AKUN_SISTEM,
        email=EMAIL_AKUN_SISTEM,
        # Hash Argon2 dari kata acak yang langsung dibuang: tidak ada yang tahu
        # password-nya. Akun juga nonaktif dan berperan sistem, jadi tidak bisa login.
        password_hash=hash_password(secrets.token_urlsafe(32)),
        peran=Peran.sistem,
        aktif=False,
    )
    db.add(akun)
    db.flush()
    return akun, True


def _kategori_bawaan(db: Session) -> tuple[Kategori, bool]:
    kategori = db.scalar(select(Kategori).where(Kategori.nama == NAMA_KATEGORI))
    if kategori:
        return kategori, False
    kategori = Kategori(nama=NAMA_KATEGORI, urutan=999)
    db.add(kategori)
    db.flush()
    return kategori, True


def _kelompokkan_tiket(baris: list[Baris]) -> dict[int, list[Baris]]:
    tiket: dict[int, list[Baris]] = {}
    for b in baris:
        tiket.setdefault(b.tiket, []).append(b)
    return tiket


def _gabung_item(baris_tiket: list[Baris]) -> list[tuple[str, int, int]]:
    """Menggabungkan produk yang sama dalam satu tiket: (nama, jumlah, harga).
    Bila harganya berbeda (jarang, kebanyakan produk DIVERS), harga item adalah
    rata-rata tertimbang yang dibulatkan ke rupiah."""
    jumlah: dict[str, int] = {}
    nilai: dict[str, int] = {}
    for b in baris_tiket:
        jumlah[b.nama] = jumlah.get(b.nama, 0) + b.jumlah
        nilai[b.nama] = nilai.get(b.nama, 0) + b.jumlah * b.harga
    return [(n, q, round(nilai[n] / q)) for n, q in jumlah.items()]


def impor(db: Session, path: Path, tanggal_impor: date | None = None) -> Ringkasan:
    """Mengimpor CSV ke database dalam satu transaksi basis data.

    Fungsi tidak memanggil commit; pemanggil yang memutuskan (CLI melakukan
    commit, tes dapat memakai rollback)."""
    tanggal_impor = tanggal_impor or date.today()
    hasil = baca_csv(path)
    r = Ringkasan(dibaca=hasil.dibaca, valid=len(hasil.baris), dibuang=hasil.dibuang)
    if not hasil.baris:
        return r

    r.geser_hari = hitung_geser_hari(max(b.waktu.date() for b in hasil.baris), tanggal_impor)
    geser = timedelta(days=r.geser_hari)
    r.tanggal_mulai = min(b.waktu.date() for b in hasil.baris) + geser
    r.tanggal_akhir = max(b.waktu.date() for b in hasil.baris) + geser

    akun, r.akun_sistem_dibuat = _akun_sistem(db)
    kategori, r.kategori_dibuat = _kategori_bawaan(db)

    tiket = _kelompokkan_tiket(hasil.baris)
    sudah_ada = set(
        db.scalars(select(Transaksi.nomor).where(Transaksi.nomor.like(f"{AWALAN_NOMOR}%")))
    )
    baru = {t: rows for t, rows in tiket.items() if f"{AWALAN_NOMOR}{t}" not in sudah_ada}
    r.transaksi_dilewati = len(tiket) - len(baru)
    if not baru:
        return r

    # Produk: dicari berdasarkan nama. Hanya produk yang dipakai transaksi baru
    # yang dibuat, sehingga produk yang sudah diganti namanya oleh admin tidak
    # muncul lagi saat impor dijalankan ulang. Harga = transaksi terakhirnya.
    produk_id = {nama: pid for pid, nama in db.execute(select(Produk.id, Produk.nama))}
    harga_terakhir: dict[str, tuple[datetime, int, int]] = {}
    for rows in baru.values():
        for b in rows:
            kunci = (b.waktu, b.tiket, b.harga)
            if b.nama not in harga_terakhir or kunci > harga_terakhir[b.nama]:
                harga_terakhir[b.nama] = kunci
    for nama in sorted(n for n in harga_terakhir if n not in produk_id):
        produk = Produk(
            nama=nama,
            kategori_id=kategori.id,
            harga=harga_terakhir[nama][2],
            umur_simpan_hari=1,
            stok=0,
        )
        db.add(produk)
        db.flush()
        produk_id[nama] = produk.id
        r.produk_dibuat += 1

    urutan_tiket = sorted(baru)
    for awal in range(0, len(urutan_tiket), UKURAN_BATCH):
        batch = urutan_tiket[awal : awal + UKURAN_BATCH]
        data_transaksi = []
        item_per_nomor: dict[str, list[tuple[str, int, int]]] = {}
        for t in batch:
            nomor = f"{AWALAN_NOMOR}{t}"
            item = _gabung_item(baru[t])
            item_per_nomor[nomor] = item
            data_transaksi.append(
                {
                    "nomor": nomor,
                    "kasir_id": akun.id,
                    "waktu": min(b.waktu for b in baru[t]) + geser,
                    "total": sum(q * h for _, q, h in item),
                    "metode": MetodeBayar.tunai,
                    "status": StatusTransaksi.lunas,
                    "uang_diterima": None,  # tidak tercatat di dataset
                    "sumber": SumberTransaksi.impor,
                }
            )
        db.execute(insert(Transaksi), data_transaksi)
        id_per_nomor = dict(
            db.execute(
                select(Transaksi.nomor, Transaksi.id).where(
                    Transaksi.nomor.in_(item_per_nomor.keys())
                )
            ).all()
        )
        data_item = [
            {
                "transaksi_id": id_per_nomor[nomor],
                "produk_id": produk_id[nama],
                "jumlah": q,
                "harga": h,
                "subtotal": q * h,
            }
            for nomor, item in item_per_nomor.items()
            for nama, q, h in item
        ]
        db.execute(insert(TransaksiItem), data_item)
        r.transaksi_dibuat += len(data_transaksi)
        r.item_dibuat += len(data_item)
    return r


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Impor dataset French Bakery ke database POS.")
    parser.add_argument("csv", nargs="?", type=Path, default=PATH_BAWAAN)
    parser.add_argument(
        "--tanggal-impor",
        type=date.fromisoformat,
        default=None,
        help="Acuan pergeseran tanggal (YYYY-MM-DD); bawaan hari ini",
    )
    args = parser.parse_args(argv)
    if not args.csv.is_file():
        print(f"Berkas tidak ditemukan: {args.csv}", file=sys.stderr)
        return 1

    from app.database import SessionLocal

    with SessionLocal() as db:
        ringkasan = impor(db, args.csv, args.tanggal_impor)
        db.commit()
    print(ringkasan.teks())
    return 0


if __name__ == "__main__":
    sys.exit(main())
