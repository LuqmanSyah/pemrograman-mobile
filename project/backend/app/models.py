"""Model tabel domain (PRD bagian 11). Skema tabel ini dimiliki Alembic;
panel Laravel hanya memetakannya dengan model Eloquent tanpa migrasi.

Konvensi:
- Nominal uang disimpan sebagai bilangan bulat rupiah (NFR-08).
- Semua kolom DATETIME berisi waktu WIB tanpa zona waktu (NFR-09). MySQL,
  FastAPI, dan Laravel sama-sama diatur ke Asia/Jakarta (UTC+7, tanpa DST).
- Revisi: 0001 akun dan data master, 0002 transaksi dan stok, 0003 prediksi,
  0004 login terakhir dan peran sistem, 0005 pemicu dan antrean pelatihan.
"""

import enum
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    Double,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class WaktuDibuatDiubah:
    """Kolom created_at/updated_at; nama mengikuti konvensi Eloquent."""

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


# ---------------------------------------------------------------------------
# Enum. Nama anggota sama dengan nilainya, sehingga isi kolom ENUM di MySQL
# terbaca apa adanya oleh Laravel.
# ---------------------------------------------------------------------------


class Peran(str, enum.Enum):
    kasir = "kasir"
    pemilik = "pemilik"
    # Akun "Data Historis" pemilik transaksi impor (PRD 7). Selalu nonaktif,
    # tidak bisa login, dan tidak bisa dipilih di panel (revisi 0004).
    sistem = "sistem"


class MetodeBayar(str, enum.Enum):
    tunai = "tunai"
    non_tunai = "non_tunai"  # Midtrans Snap


class StatusTransaksi(str, enum.Enum):
    menunggu_pembayaran = "menunggu_pembayaran"
    lunas = "lunas"
    gagal = "gagal"
    dibatalkan = "dibatalkan"


class SumberTransaksi(str, enum.Enum):
    aplikasi = "aplikasi"
    impor = "impor"


class JenisPergerakan(str, enum.Enum):
    produksi = "produksi"
    penjualan = "penjualan"  # termasuk penahanan stok pembayaran non-tunai
    pengembalian = "pengembalian"  # pembatalan transaksi atau pembayaran gagal
    penyesuaian = "penyesuaian"


class JenisPenyesuaian(str, enum.Enum):
    sisa = "sisa"  # sisa akhir hari / terbuang (US-17)
    rusak = "rusak"
    koreksi = "koreksi"


class StatusPelatihan(str, enum.Enum):
    antre = "antre"
    berjalan = "berjalan"
    selesai = "selesai"
    gagal = "gagal"


class PemicuPelatihan(str, enum.Enum):
    terjadwal = "terjadwal"  # worker, setiap hari pada pengaturan.jam_pelatihan
    manual = "manual"  # tombol "Latih ulang sekarang" di panel


class MetodePrediksi(str, enum.Enum):
    model = "model"  # LightGBM
    seasonal_naive = "seasonal_naive"
    rata_rata_7 = "rata_rata_7"


# ---------------------------------------------------------------------------
# Revisi 0001: akun dan data master
# ---------------------------------------------------------------------------


class User(WaktuDibuatDiubah, Base):
    """Akun aplikasi Android (kasir/pemilik), dibuat admin dari panel.
    Akun panel ada di tabel `admins` milik Laravel, terpisah dari tabel ini."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    nama: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(150), unique=True)
    # Hash Argon2id; ditulis panel (PHP) dan diverifikasi FastAPI (pwdlib).
    password_hash: Mapped[str] = mapped_column(String(255))
    peran: Mapped[Peran] = mapped_column(Enum(Peran))
    aktif: Mapped[bool] = mapped_column(default=True)
    # Diisi saat login berhasil; ditampilkan di panel (W06). Revisi 0004.
    login_terakhir: Mapped[datetime | None] = mapped_column(DateTime)


class Kategori(WaktuDibuatDiubah, Base):
    __tablename__ = "kategori"

    id: Mapped[int] = mapped_column(primary_key=True)
    nama: Mapped[str] = mapped_column(String(50), unique=True)
    urutan: Mapped[int] = mapped_column(default=0)
    aktif: Mapped[bool] = mapped_column(default=True)

    produk: Mapped[list["Produk"]] = relationship(back_populates="kategori")


class Produk(WaktuDibuatDiubah, Base):
    __tablename__ = "produk"
    __table_args__ = (
        CheckConstraint("harga > 0", name="harga_positif"),
        CheckConstraint("umur_simpan_hari >= 1", name="umur_simpan_minimal"),
        # Pengaman terakhir NFR-07: stok tidak pernah negatif.
        CheckConstraint("stok >= 0", name="stok_tidak_negatif"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nama: Mapped[str] = mapped_column(String(100), unique=True)
    # RESTRICT: kategori yang masih dipakai tidak dapat dihapus (US-04).
    kategori_id: Mapped[int] = mapped_column(
        ForeignKey("kategori.id", ondelete="RESTRICT"), index=True
    )
    harga: Mapped[int]
    umur_simpan_hari: Mapped[int] = mapped_column(default=1)
    # Path relatif di penyimpanan bersama, misalnya "produk/3f2a.webp".
    foto: Mapped[str | None] = mapped_column(String(255))
    # Stok saat ini; selalu sama dengan saldo terakhir kartu stok (KS-3).
    stok: Mapped[int] = mapped_column(default=0)
    aktif: Mapped[bool] = mapped_column(default=True)

    kategori: Mapped[Kategori] = relationship(back_populates="produk")


class Pengaturan(Base):
    """Pengaturan prediksi (US-25). Hanya satu baris, id = 1, dibuat revisi 0001."""

    __tablename__ = "pengaturan"
    __table_args__ = (
        CheckConstraint("id = 1", name="satu_baris"),
        CheckConstraint("faktor_pengaman BETWEEN 0 AND 2", name="faktor_pengaman_rentang"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    # k pada rumus rekomendasi (PRD 5.7).
    faktor_pengaman: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("0.50"))
    jam_pelatihan: Mapped[time] = mapped_column(Time, default=time(23, 0))
    # Hari tutup mingguan, nomor hari ISO (1 = Senin ... 7 = Minggu), mis. [3].
    hari_tutup: Mapped[list[int]] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


# ---------------------------------------------------------------------------
# Revisi 0002: transaksi dan stok
# ---------------------------------------------------------------------------


class Transaksi(WaktuDibuatDiubah, Base):
    __tablename__ = "transaksi"
    __table_args__ = (
        CheckConstraint("total > 0", name="total_positif"),
        # Riwayat kasir: transaksi miliknya per tanggal (US-10).
        Index("ix_transaksi_kasir_waktu", "kasir_id", "waktu"),
        # Laporan dan data latih: hanya status lunas per rentang waktu.
        Index("ix_transaksi_status_waktu", "status", "waktu"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Juga dipakai sebagai order_id Midtrans; transaksi impor: "IMP-<ticket>".
    nomor: Mapped[str] = mapped_column(String(30), unique=True)
    kasir_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    waktu: Mapped[datetime] = mapped_column(DateTime, index=True)
    total: Mapped[int]
    metode: Mapped[MetodeBayar] = mapped_column(Enum(MetodeBayar))
    status: Mapped[StatusTransaksi] = mapped_column(Enum(StatusTransaksi))
    # Hanya untuk tunai; kembalian = uang_diterima - total.
    uang_diterima: Mapped[int | None]
    sumber: Mapped[SumberTransaksi] = mapped_column(
        Enum(SumberTransaksi), default=SumberTransaksi.aplikasi
    )
    # Header Idempotency-Key dari aplikasi (US-08 KP 5). NULL untuk impor.
    kunci_idempoten: Mapped[str | None] = mapped_column(String(64), unique=True)
    # Pembatalan dari panel (US-11). Admin ada di tabel milik Laravel,
    # jadi yang disimpan namanya, bukan foreign key.
    alasan_batal: Mapped[str | None] = mapped_column(String(255))
    dibatalkan_oleh: Mapped[str | None] = mapped_column(String(100))
    dibatalkan_pada: Mapped[datetime | None] = mapped_column(DateTime)

    kasir: Mapped[User] = relationship()
    item: Mapped[list["TransaksiItem"]] = relationship(
        back_populates="transaksi", cascade="all, delete-orphan"
    )
    pembayaran: Mapped["PembayaranMidtrans | None"] = relationship(
        back_populates="transaksi", cascade="all, delete-orphan"
    )


class TransaksiItem(Base):
    __tablename__ = "transaksi_item"
    __table_args__ = (
        # Produk yang sama dalam satu transaksi digabung menjadi satu baris.
        UniqueConstraint("transaksi_id", "produk_id"),
        CheckConstraint("jumlah > 0", name="jumlah_positif"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    transaksi_id: Mapped[int] = mapped_column(ForeignKey("transaksi.id", ondelete="CASCADE"))
    # RESTRICT: produk yang pernah terjual tidak dapat dihapus (US-05 KP 4).
    produk_id: Mapped[int] = mapped_column(
        ForeignKey("produk.id", ondelete="RESTRICT"), index=True
    )
    jumlah: Mapped[int]
    # Harga saat transaksi terjadi (US-05 KP 3).
    harga: Mapped[int]
    subtotal: Mapped[int]

    transaksi: Mapped[Transaksi] = relationship(back_populates="item")
    produk: Mapped[Produk] = relationship()


class PembayaranMidtrans(WaktuDibuatDiubah, Base):
    __tablename__ = "pembayaran_midtrans"

    id: Mapped[int] = mapped_column(primary_key=True)
    transaksi_id: Mapped[int] = mapped_column(
        ForeignKey("transaksi.id", ondelete="CASCADE"), unique=True
    )
    order_id: Mapped[str] = mapped_column(String(50), unique=True)
    snap_token: Mapped[str] = mapped_column(String(255))
    # Disimpan agar aplikasi dapat membuka ulang halaman Snap yang sama.
    redirect_url: Mapped[str] = mapped_column(String(255))
    kedaluwarsa_pada: Mapped[datetime] = mapped_column(DateTime)
    # Diisi dari notifikasi atau API status Midtrans.
    midtrans_transaction_id: Mapped[str | None] = mapped_column(String(64))
    jenis_pembayaran: Mapped[str | None] = mapped_column(String(30))  # qris, gopay, ...
    status_midtrans: Mapped[str | None] = mapped_column(String(20))  # pending, settlement, ...
    waktu_lunas: Mapped[datetime | None] = mapped_column(DateTime)
    notifikasi_terakhir: Mapped[dict | None] = mapped_column(JSON)

    transaksi: Mapped[Transaksi] = relationship(back_populates="pembayaran")


class PergerakanStok(Base):
    """Kartu stok (US-18). Satu baris per perubahan stok produk."""

    __tablename__ = "pergerakan_stok"
    __table_args__ = (
        Index("ix_pergerakan_stok_produk_waktu", "produk_id", "waktu"),
        CheckConstraint("jumlah <> 0", name="jumlah_bukan_nol"),
        CheckConstraint("saldo >= 0", name="saldo_tidak_negatif"),
        CheckConstraint(
            "(jenis = 'penyesuaian') = (jenis_penyesuaian IS NOT NULL)",
            name="jenis_penyesuaian_sesuai",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    produk_id: Mapped[int] = mapped_column(ForeignKey("produk.id", ondelete="RESTRICT"))
    waktu: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    jenis: Mapped[JenisPergerakan] = mapped_column(Enum(JenisPergerakan))
    jenis_penyesuaian: Mapped[JenisPenyesuaian | None] = mapped_column(Enum(JenisPenyesuaian))
    # Positif menambah stok, negatif mengurangi.
    jumlah: Mapped[int]
    # Stok produk setelah pergerakan ini.
    saldo: Mapped[int]
    # Referensi: transaksi (penjualan/pengembalian) atau nama pencatat (panel).
    transaksi_id: Mapped[int | None] = mapped_column(
        ForeignKey("transaksi.id", ondelete="RESTRICT"), index=True
    )
    dicatat_oleh: Mapped[str | None] = mapped_column(String(100))
    # Alasan penyesuaian (wajib untuk penyesuaian, US-16 KP 2).
    keterangan: Mapped[str | None] = mapped_column(String(255))

    produk: Mapped[Produk] = relationship()
    transaksi: Mapped[Transaksi | None] = relationship()


# ---------------------------------------------------------------------------
# Revisi 0003: prediksi
# ---------------------------------------------------------------------------


class ModelVersi(WaktuDibuatDiubah, Base):
    """Satu baris per pelatihan (US-23, US-24). Hanya satu versi yang aktif;
    aturan ini dijaga oleh worker pelatihan."""

    __tablename__ = "model_versi"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Revisi 0006: nomor versi berurutan untuk label "v3". Tidak memakai id
    # karena auto-increment MySQL berlompat (INSERT yang ditolak indeks unik
    # atau dibatalkan tetap memakan nilai). Diisi max + 1 saat baris dibuat;
    # dua pemicu bersamaan tetap aman karena yang kalah ditolak indeks unik
    # `sedang_diproses` atau `nomor`.
    nomor: Mapped[int] = mapped_column(unique=True, default=lambda ctx: _nomor_berikutnya(ctx))
    status: Mapped[StatusPelatihan] = mapped_column(
        Enum(StatusPelatihan), default=StatusPelatihan.antre
    )
    aktif: Mapped[bool] = mapped_column(default=False, index=True)
    mulai_latih: Mapped[datetime | None] = mapped_column(DateTime)
    selesai_latih: Mapped[datetime | None] = mapped_column(DateTime)
    data_mulai: Mapped[date | None] = mapped_column(Date)
    data_sampai: Mapped[date | None] = mapped_column(Date)
    jumlah_data: Mapped[int | None]
    parameter: Mapped[dict | None] = mapped_column(JSON)
    # WAPE/MAE/bias keseluruhan dan per produk, plus hasil simulasi KS-2.
    metrik: Mapped[dict | None] = mapped_column(JSON)
    # Lokasi berkas joblib, relatif terhadap folder artifacts.
    path_berkas: Mapped[str | None] = mapped_column(String(255))
    # Alasan gagal atau alasan model tidak diaktifkan (US-24 KP 3), serta
    # jumlah transaksi uji yang tersaring dari data latih (DESAIN-TEKNIS 6.4).
    catatan: Mapped[str | None] = mapped_column(String(500))
    # Revisi 0005: siapa yang memicu pelatihan (kolom Pemicu di halaman Model).
    pemicu: Mapped[PemicuPelatihan] = mapped_column(
        Enum(PemicuPelatihan), default=PemicuPelatihan.manual
    )
    dipicu_oleh: Mapped[str | None] = mapped_column(String(100))
    # Bernilai 1 selama antre atau berjalan, NULL setelahnya. Indeks unik pada
    # kolom ini membuat basis data sendiri menolak pelatihan kedua yang antre
    # bersamaan (409 di POST /internal/model/latih), juga bila panel dan
    # jadwal worker mengantrekan pada saat yang sama. NULL boleh berulang.
    sedang_diproses: Mapped[int | None] = mapped_column(
        Computed("CASE WHEN status IN ('antre', 'berjalan') THEN 1 END", persisted=True),
        unique=True,
    )

    @property
    def versi(self) -> str:
        return f"v{self.nomor}"


def _nomor_berikutnya(ctx) -> int:
    # Beberapa baris dalam satu flush berbagi satu konteks eksekusi dan
    # dihitung sebelum ada yang tersimpan, jadi nomornya dilanjutkan di sini.
    terakhir = getattr(ctx, "_nomor_model_terakhir", None)
    if terakhir is None:
        terakhir = ctx.connection.execute(text("SELECT COALESCE(MAX(nomor), 0) FROM model_versi")).scalar_one()
    ctx._nomor_model_terakhir = terakhir + 1
    return terakhir + 1


class Prediksi(Base):
    """Prediksi 7 hari ke depan per produk (PRD 5.10). Satu baris per produk
    per tanggal; ditimpa setiap kali prediksi dihitung ulang."""

    __tablename__ = "prediksi"
    __table_args__ = (UniqueConstraint("produk_id", "tanggal"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    produk_id: Mapped[int] = mapped_column(ForeignKey("produk.id", ondelete="CASCADE"))
    tanggal: Mapped[date] = mapped_column(Date, index=True)
    nilai: Mapped[float] = mapped_column(Double)
    metode: Mapped[MetodePrediksi] = mapped_column(Enum(MetodePrediksi))
    # σ(i) pada rumus rekomendasi (PRD 5.7): simpangan baku galat produk ini.
    simpangan_galat: Mapped[float] = mapped_column(Double)
    model_versi_id: Mapped[int | None] = mapped_column(
        ForeignKey("model_versi.id", ondelete="SET NULL"), index=True
    )
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    produk: Mapped[Produk] = relationship()
    model_versi: Mapped[ModelVersi | None] = relationship()
