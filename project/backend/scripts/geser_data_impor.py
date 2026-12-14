"""Menggeser tanggal transaksi impor mendekati hari ini (DESAIN-TEKNIS 6.4).

Data impor berakhir pada tanggal impor (11 Des 2026 untuk impor pertama).
Hari-hari setelahnya tanpa transaksi dianggap tutup oleh model, jadi jeda
beberapa hari tidak masalah: lag 7 hari ke atas diisi NaN dan pembanding
memakai minggu sebelumnya. Bila jedanya sudah berminggu-minggu (misalnya
saat demo), prediksi hanya bertumpu pada pembanding cadangan. Skrip ini
menggeser semua transaksi `IMP-` maju kelipatan 7 hari, sehingga hari dalam
seminggu tetap sama dan tanggal terakhir jatuh paling dekat sebelum tanggal
acuan (bawaan: hari ini), lalu dapat mengantrekan pelatihan ulang.

Pemakaian (dari folder project/):

    docker compose exec api python -m scripts.geser_data_impor --dry-run
    docker compose exec api python -m scripts.geser_data_impor --latih

Penggeseran ditolak bila sudah ada transaksi aplikasi yang dipakai sebagai
data latih pada rentang tanggal tujuan, karena hari itu akan terhitung
dua kali. Transaksi uji (UJI-, akun uji) tidak menghalangi. Gunakan --paksa
bila memang disengaja.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import and_, func, literal_column, select, update
from sqlalchemy.orm import Session

from app.layanan import data_latih
from app.models import SumberTransaksi, Transaksi
from scripts.impor_dataset import AWALAN_NOMOR, hitung_geser_hari


@dataclass
class HasilGeser:
    geser_hari: int
    jumlah_transaksi: int
    akhir_lama: date | None
    akhir_baru: date | None
    bentrok: int = 0
    diterapkan: bool = False

    def teks(self) -> str:
        if self.akhir_lama is None:
            return "Belum ada transaksi impor."
        if self.geser_hari == 0:
            return f"Data impor sudah berakhir {self.akhir_lama:%d-%m-%Y}; tidak perlu digeser."
        baris = [
            (f"{self.jumlah_transaksi} transaksi impor digeser {self.geser_hari} hari "
            f"({self.geser_hari // 7} minggu): akhir {self.akhir_lama:%d-%m-%Y} -> {self.akhir_baru:%d-%m-%Y}."),
        ]
        if self.bentrok:
            baris.append(
                f"{self.bentrok} transaksi aplikasi data latih sudah ada sampai {self.akhir_baru:%d-%m-%Y}."
            )
        baris.append("Diterapkan." if self.diterapkan else "Belum diterapkan (dry run atau ditolak).")
        return "\n".join(baris)


def _filter_impor():
    return and_(Transaksi.sumber == SumberTransaksi.impor, Transaksi.nomor.like(f"{AWALAN_NOMOR}%"))


def _waktu_digeser(db: Session, hari: int):
    """Ekspresi `waktu + hari` yang benar di MySQL dan SQLite (tes)."""
    if db.get_bind().dialect.name == "sqlite":
        return func.datetime(Transaksi.waktu, f"+{hari} days")
    return func.date_add(Transaksi.waktu, literal_column(f"INTERVAL {int(hari)} DAY"))


def geser(
    db: Session,
    acuan: date,
    *,
    terapkan: bool = True,
    paksa: bool = False,
    mulai_aplikasi: date | None = None,
) -> HasilGeser:
    akhir, jumlah = db.execute(select(func.max(Transaksi.waktu), func.count()).where(_filter_impor())).one()
    if akhir is None:
        return HasilGeser(0, 0, None, None)
    akhir_lama = akhir.date() if hasattr(akhir, "date") else date.fromisoformat(str(akhir)[:10])
    hari = hitung_geser_hari(akhir_lama, acuan)
    hasil = HasilGeser(hari, jumlah, akhir_lama, akhir_lama + timedelta(days=hari))
    if hari == 0:
        return hasil

    # Transaksi aplikasi yang akan tumpang tindih dengan data impor yang digeser.
    hasil.bentrok = db.scalar(
        select(func.count())
        .select_from(Transaksi)
        .where(
            Transaksi.sumber == SumberTransaksi.aplikasi,
            Transaksi.waktu < hasil.akhir_baru + timedelta(days=1),
            *data_latih.kondisi(mulai_aplikasi),
        )
    )
    if not terapkan or (hasil.bentrok and not paksa):
        return hasil

    db.execute(
        update(Transaksi)
        .where(_filter_impor())
        .values(waktu=_waktu_digeser(db, hari))
        .execution_options(synchronize_session=False)
    )
    db.commit()
    hasil.diterapkan = True
    return hasil


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Geser tanggal transaksi impor mendekati hari ini.")
    parser.add_argument("--acuan", type=date.fromisoformat, default=date.today(),
                        help="tanggal acuan YYYY-MM-DD (bawaan hari ini); data berakhir sebelum tanggal ini")
    parser.add_argument("--dry-run", action="store_true", help="hanya menghitung, tidak mengubah data")
    parser.add_argument("--paksa", action="store_true", help="tetap geser walau ada transaksi aplikasi yang bentrok")
    parser.add_argument("--latih", action="store_true", help="antrekan pelatihan ulang setelah digeser")
    args = parser.parse_args(argv)

    from app.config import settings
    from app.database import SessionLocal
    from app.layanan import pelatihan
    from app.models import PemicuPelatihan

    with SessionLocal() as db:
        hasil = geser(db, args.acuan, terapkan=not args.dry_run, paksa=args.paksa,
                      mulai_aplikasi=settings.data_latih_aplikasi_mulai)
        print(hasil.teks())
        if hasil.bentrok and not args.paksa and not args.dry_run:
            print("Ditolak: gunakan --paksa bila disengaja.", file=sys.stderr)
            return 1
        if hasil.diterapkan and args.latih:
            try:
                mv = pelatihan.antrekan(db, PemicuPelatihan.manual, "Skrip geser data impor")
                print(f"Pelatihan {mv.versi} diantrekan; worker akan mengambilnya.")
            except pelatihan.PelatihanSedangBerjalan as e:
                print(f"Pelatihan tidak diantrekan: {e}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
