"""Produk berisiko habis sebelum toko tutup (PRD 5.9, US-22).

    sisa_permintaan(i) = ŷ(i, hari ini) × sisa_proporsi(hari, jam)
    berisiko habis     = stok_saat_ini(i) < sisa_permintaan(i)

Dihitung setiap kali diminta (dashboard aplikasi dan panel, layar Stok
pemilik) dari prediksi tersimpan dan profil jam; tidak butuh pelatihan ulang.

Produk berstok 0 tidak dimasukkan: produk itu sudah "Habis" dan ditandai
begitu di layar Stok. Daftar ini untuk produk yang masih ada di etalase
tetapi diperkirakan tidak cukup sampai tutup. Sebelum toko buka sisa
proporsinya 1 (seluruh prediksi hari itu), setelah tutup 0 (tidak ada yang
berisiko), mengikuti profil jam.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from ..models import Produk
from . import profil_jam
from .rekomendasi import ceil_aman, prediksi_tanggal


@dataclass(frozen=True)
class RisikoHabis:
    produk: Produk
    stok: int
    prediksi_hari_ini: float
    sisa_permintaan: float

    @property
    def perkiraan_terjual(self) -> int:
        """Perkiraan unit terjual sampai tutup, dibulatkan ke atas."""
        return ceil_aman(self.sisa_permintaan)

    @property
    def selisih(self) -> int:
        """Negatif: kekurangan yang diperkirakan (wireframe P01: "−5")."""
        return self.stok - self.perkiraan_terjual


def hitung(db: Session, sekarang: datetime, profil: profil_jam.ProfilJam | None = None) -> list[RisikoHabis]:
    """Produk berisiko habis hari ini pada waktu `sekarang`, kekurangan
    terbesar lebih dulu."""
    profil = profil or profil_jam.hitung(db, sekarang.date())
    proporsi = profil.sisa_proporsi(sekarang)
    hasil = []
    for p in prediksi_tanggal(db, sekarang.date()):
        r = RisikoHabis(p.produk, p.produk.stok, p.nilai, p.nilai * proporsi)
        # Dibandingkan dengan angka bulat yang ditampilkan, agar baris yang
        # tampil selalu punya selisih negatif.
        if r.stok > 0 and r.selisih < 0:
            hasil.append(r)
    hasil.sort(key=lambda r: (r.selisih, r.produk.nama))
    return hasil
