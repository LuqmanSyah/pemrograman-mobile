"""Antrean pelatihan model (US-24, DESAIN-TEKNIS 6.4).

Tabel `model_versi` sekaligus menjadi antrean: panel (lewat
`POST /internal/model/latih`) dan jadwal worker sama-sama menambah baris
berstatus `antre`, lalu worker mengambilnya. Modul ini tidak memakai pandas,
sehingga dapat dipanggil API; pelatihannya sendiri ada di
`app/ml/pelatihan.py`.

Paling banyak satu pelatihan antre atau berjalan. Selain pemeriksaan biasa,
basis data menjaganya dengan indeks unik pada kolom terhitung
`sedang_diproses` (revisi 0005), sehingga dua permintaan yang datang
bersamaan tidak bisa sama-sama lolos.
"""

from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import ModelVersi, PemicuPelatihan, StatusPelatihan

DIPROSES = (StatusPelatihan.antre, StatusPelatihan.berjalan)


class PelatihanSedangBerjalan(Exception):
    def __init__(self, model_versi: ModelVersi | None):
        self.model_versi = model_versi
        status = model_versi.status.value if model_versi else "antre"
        nomor = f" {model_versi.versi}" if model_versi else ""
        super().__init__(f"Pelatihan{nomor} masih {status}. Tunggu sampai selesai.")


def sedang_diproses(db: Session) -> ModelVersi | None:
    return db.scalar(select(ModelVersi).where(ModelVersi.status.in_(DIPROSES)).order_by(ModelVersi.id))


def antrekan(
    db: Session,
    pemicu: PemicuPelatihan,
    dipicu_oleh: str | None = None,
    sekarang: datetime | None = None,
) -> ModelVersi:
    """Menambah pelatihan berstatus `antre`. Melempar PelatihanSedangBerjalan
    bila sudah ada yang antre atau berjalan."""
    if ada := sedang_diproses(db):
        raise PelatihanSedangBerjalan(ada)
    waktu = sekarang or datetime.now().replace(microsecond=0)
    mv = ModelVersi(
        status=StatusPelatihan.antre,
        pemicu=pemicu,
        dipicu_oleh=dipicu_oleh,
        created_at=waktu,
        updated_at=waktu,
    )
    db.add(mv)
    try:
        db.commit()
    except IntegrityError:
        # Permintaan lain mengantrekan di antara pemeriksaan dan INSERT.
        db.rollback()
        raise PelatihanSedangBerjalan(sedang_diproses(db)) from None
    return mv


def ambil_antrean(db: Session, sekarang: datetime | None = None) -> ModelVersi | None:
    """Worker: mengubah pelatihan antre tertua menjadi `berjalan`. Pembaruan
    bersyarat status, jadi satu baris hanya bisa diambil sekali."""
    mv = db.scalar(
        select(ModelVersi).where(ModelVersi.status == StatusPelatihan.antre).order_by(ModelVersi.id)
    )
    if mv is None:
        return None
    waktu = sekarang or datetime.now().replace(microsecond=0)
    hasil = db.execute(
        update(ModelVersi)
        .where(ModelVersi.id == mv.id, ModelVersi.status == StatusPelatihan.antre)
        .values(status=StatusPelatihan.berjalan, mulai_latih=waktu, updated_at=waktu)
    )
    db.commit()
    if hasil.rowcount != 1:
        return None
    db.refresh(mv)
    return mv


def pulihkan_terputus(db: Session, sekarang: datetime | None = None) -> int:
    """Setelah kunci worker didapat, pelatihan yang masih `berjalan` pasti terputus
    (worker berhenti di tengah jalan), jadi ditandai gagal."""
    waktu = sekarang or datetime.now().replace(microsecond=0)
    hasil = db.execute(
        update(ModelVersi)
        .where(ModelVersi.status == StatusPelatihan.berjalan)
        .values(
            status=StatusPelatihan.gagal,
            selesai_latih=waktu,
            updated_at=waktu,
            catatan="Worker berhenti sebelum pelatihan selesai",
        )
    )
    db.commit()
    return hasil.rowcount


def jadwal_terakhir(sekarang: datetime, jam) -> datetime:
    """Waktu jadwal harian terakhir yang sudah lewat (hari ini atau kemarin)."""
    hari_ini = datetime.combine(sekarang.date(), jam)
    return hari_ini if sekarang >= hari_ini else hari_ini - timedelta(days=1)


def perlu_terjadwal(db: Session, sekarang: datetime, jam) -> bool:
    """True bila belum ada pelatihan (pemicu apa pun) yang diantrekan sejak
    jadwal terakhir. Jadwal yang terlewat karena worker mati dikejar saat
    worker hidup lagi; pelatihan manual setelah jadwal dihitung sudah cukup."""
    batas = jadwal_terakhir(sekarang, jam)
    return db.scalar(select(ModelVersi.id).where(ModelVersi.created_at >= batas).limit(1)) is None
