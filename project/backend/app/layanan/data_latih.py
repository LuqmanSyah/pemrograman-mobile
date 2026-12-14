"""Transaksi yang boleh dipakai sebagai data latih (PRD 5.1, DESAIN-TEKNIS 6.4).

Data latih adalah transaksi `lunas`, termasuk hasil impor, dikurangi
transaksi buatan pengujian:

1. nomor berawalan `UJI-` (skrip uji SQL M3);
2. transaksi milik akun uji, yaitu email berawalan `kasir-uji-` atau
   `pemilik-uji-` (uji manual M4 dan M5);
3. transaksi aplikasi sebelum `DATA_LATIH_APLIKASI_MULAI`, untuk uji manual
   yang memakai akun biasa. Kosong berarti semua transaksi aplikasi dipakai.

Modul ini tidak memakai pandas, sehingga dapat dipakai API (profil jam) dan
worker (`app/ml/data.py`) sekaligus.
"""

from dataclasses import dataclass
from datetime import date, datetime, time

from sqlalchemy import ColumnElement, and_, func, not_, or_, select
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from ..models import StatusTransaksi, SumberTransaksi, Transaksi, User

AWALAN_NOMOR_UJI = "UJI-"
AWALAN_EMAIL_UJI = ("kasir-uji-", "pemilik-uji-")


def _pola(awalan: str) -> str:
    # "-" dan huruf biasa tidak punya arti khusus di LIKE; "_" tidak dipakai.
    return f"{awalan}%"


def _nomor_uji() -> ColumnElement[bool]:
    return Transaksi.nomor.like(_pola(AWALAN_NOMOR_UJI))


def _akun_uji() -> ColumnElement[bool]:
    akun = select(User.id).where(or_(*(User.email.like(_pola(a)) for a in AWALAN_EMAIL_UJI)))
    return Transaksi.kasir_id.in_(akun)


def _aplikasi_terlalu_awal(mulai_aplikasi: date | None) -> ColumnElement[bool] | None:
    if mulai_aplikasi is None:
        return None
    return and_(
        Transaksi.sumber == SumberTransaksi.aplikasi,
        Transaksi.waktu < datetime.combine(mulai_aplikasi, time()),
    )


def kondisi(mulai_aplikasi: date | None = None) -> list[ColumnElement[bool]]:
    """Syarat WHERE untuk tabel `transaksi`: lunas dan bukan transaksi uji."""
    syarat = [Transaksi.status == StatusTransaksi.lunas, not_(_nomor_uji()), not_(_akun_uji())]
    if (awal := _aplikasi_terlalu_awal(mulai_aplikasi)) is not None:
        syarat.append(not_(awal))
    return syarat


@dataclass(frozen=True)
class JumlahTersaring:
    """Banyaknya transaksi lunas yang dikeluarkan dari data latih, per saringan.
    Satu transaksi hanya dihitung pada saringan pertama yang menangkapnya."""

    nomor_uji: int
    akun_uji: int
    aplikasi_sebelum_mulai: int

    @property
    def total(self) -> int:
        return self.nomor_uji + self.akun_uji + self.aplikasi_sebelum_mulai

    def ke_teks(self, mulai_aplikasi: date | None) -> str:
        batas = mulai_aplikasi.isoformat() if mulai_aplikasi else "tidak diatur"
        return (
            f"Transaksi uji tersaring: {self.nomor_uji} bernomor UJI-, "
            f"{self.akun_uji} dari akun uji, {self.aplikasi_sebelum_mulai} transaksi "
            f"aplikasi sebelum DATA_LATIH_APLIKASI_MULAI ({batas})."
        )


def hitung_tersaring(
    db: Session | Connection, mulai_aplikasi: date | None = None, sebelum: date | None = None
) -> JumlahTersaring:
    """Jumlah transaksi per saringan, dibatasi tanggal `sebelum` yang sama
    dengan data latih."""

    def hitung(*syarat) -> int:
        q = select(func.count()).select_from(Transaksi).where(
            Transaksi.status == StatusTransaksi.lunas, *syarat
        )
        if sebelum is not None:
            q = q.where(Transaksi.waktu < datetime.combine(sebelum, time()))
        return int(db.execute(q).scalar_one())

    awal = _aplikasi_terlalu_awal(mulai_aplikasi)
    return JumlahTersaring(
        nomor_uji=hitung(_nomor_uji()),
        akun_uji=hitung(not_(_nomor_uji()), _akun_uji()),
        aplikasi_sebelum_mulai=(
            0 if awal is None else hitung(not_(_nomor_uji()), not_(_akun_uji()), awal)
        ),
    )
