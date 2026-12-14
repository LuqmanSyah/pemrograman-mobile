"""Worker pelatihan model (PRD 5.10, DESAIN-TEKNIS 2.2 dan 6.4).

Dijalankan sebagai layanan compose terpisah dari API:

    python -m app.worker

Loop sederhana tanpa pustaka penjadwal. Setiap `INTERVAL_DETIK`:

1. Bila jadwal harian (`pengaturan.jam_pelatihan`, bawaan 23.00 WIB) sudah
   lewat dan belum ada pelatihan sejak jadwal itu, antrekan pelatihan
   terjadwal. Jam dibaca ulang setiap putaran, jadi perubahan dari halaman
   Pengaturan langsung berlaku. Jadwal yang terlewat saat worker mati
   dikejar saat worker hidup lagi.
2. Ambil pelatihan antre tertua (dari jadwal atau dari panel), jalankan
   sampai selesai.

Antrean disimpan di tabel `model_versi`, sehingga panel bisa menampilkan
statusnya dan antrean tidak hilang bila worker dimulai ulang. Hanya ada satu
worker; dua pelatihan bersamaan juga dicegah indeks unik `sedang_diproses`.
"""

import logging
import signal
import threading
from datetime import datetime, time

from sqlalchemy import select, text

from .config import settings
from .database import SessionLocal
from .layanan import pelatihan as antrean
from .models import PemicuPelatihan, Pengaturan

INTERVAL_DETIK = 5
JAM_BAWAAN = time(23, 0)

log = logging.getLogger("worker")


class Worker:
    def __init__(self, session_factory=SessionLocal, sekarang=None):
        self.session_factory = session_factory
        self.sekarang = sekarang or (lambda: datetime.now().replace(microsecond=0))
        self.berhenti = threading.Event()

    def mulai(self) -> None:
        log.info("Worker berjalan; artifacts di %s", settings.artifacts_dir)
        while not self.berhenti.is_set():
            try:
                self.putaran()
            except Exception:
                log.exception("Putaran worker gagal")
            self.berhenti.wait(INTERVAL_DETIK)
        log.info("Worker berhenti")

    def putaran(self) -> bool:
        """Satu putaran: jadwal lalu antrean. True bila ada pelatihan dijalankan."""
        with self.session_factory() as db:
            engine = db.get_bind()
            if engine.dialect.name != "mysql":  # SQLite di tes
                return self._proses(db)

            # Koneksi khusus menjaga kunci lintas commit selama satu putaran.
            # Worker kedua tidak boleh memulihkan pelatihan yang masih hidup.
            with engine.connect() as kunci:
                if kunci.scalar(text("SELECT GET_LOCK(CONCAT(DATABASE(), '.worker'), 0)")) != 1:
                    return False
                try:
                    return self._proses(db)
                finally:
                    kunci.execute(text("SELECT RELEASE_LOCK(CONCAT(DATABASE(), '.worker'))"))

    def _proses(self, db) -> bool:
        if n := antrean.pulihkan_terputus(db, self.sekarang()):
            log.warning("%d pelatihan yang terputus ditandai gagal", n)
        self.cek_jadwal(db)
        mv = antrean.ambil_antrean(db, self.sekarang())
        if mv is None:
            return False
        log.info("Mulai pelatihan %s (%s)", mv.versi, mv.pemicu.value)
        from .ml.pelatihan import jalankan  # paket ML hanya dimuat bila perlu

        jalankan(db, mv, self.sekarang())
        return True

    def cek_jadwal(self, db) -> None:
        jam = db.scalar(select(Pengaturan.jam_pelatihan).where(Pengaturan.id == 1)) or JAM_BAWAAN
        sekarang = self.sekarang()
        if not antrean.perlu_terjadwal(db, sekarang, jam):
            return
        try:
            mv = antrean.antrekan(db, PemicuPelatihan.terjadwal, "Jadwal harian", sekarang)
            log.info("Pelatihan terjadwal %s diantrekan", mv.versi)
        except antrean.PelatihanSedangBerjalan:
            # Ada pelatihan manual yang antre atau berjalan; jadwal dianggap
            # terpenuhi oleh pelatihan itu (dibuat sejak jadwal) atau dicoba
            # lagi di putaran berikutnya.
            pass


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    worker = Worker()
    # docker compose stop mengirim SIGTERM: selesaikan putaran lalu berhenti.
    for sinyal in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sinyal, lambda *_: worker.berhenti.set())
    worker.mulai()


if __name__ == "__main__":
    main()
