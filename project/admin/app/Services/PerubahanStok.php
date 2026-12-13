<?php

namespace App\Services;

use App\Enums\JenisPenyesuaian;
use App\Enums\JenisPergerakan;
use InvalidArgumentException;

/**
 * Satu perubahan stok yang akan ditulis LayananStok menjadi satu baris kartu
 * stok. Aturan jenis dan tanda jumlah diperiksa di sini, sebelum basis data
 * disentuh; CHECK di MySQL tetap menjadi pengaman terakhir.
 */
final readonly class PerubahanStok
{
    public function __construct(
        public int $produkId,
        public JenisPergerakan $jenis,
        /** Positif menambah stok, negatif mengurangi. */
        public int $jumlah,
        public string $pencatat,
        public ?JenisPenyesuaian $jenisPenyesuaian = null,
        public ?string $keterangan = null,
        public ?int $transaksiId = null,
    ) {
        if ($jumlah === 0) {
            throw new InvalidArgumentException('Jumlah perubahan stok tidak boleh 0.');
        }
        if (($jenis === JenisPergerakan::Penyesuaian) !== ($jenisPenyesuaian !== null)) {
            throw new InvalidArgumentException('Jenis penyesuaian wajib diisi untuk penyesuaian, dan hanya untuk penyesuaian.');
        }
        $harusMenambah = in_array($jenis, [JenisPergerakan::Produksi, JenisPergerakan::Pengembalian], true);
        $harusMengurangi = $jenis === JenisPergerakan::Penjualan
            || in_array($jenisPenyesuaian, [JenisPenyesuaian::Sisa, JenisPenyesuaian::Rusak], true);
        if (($harusMenambah && $jumlah < 0) || ($harusMengurangi && $jumlah > 0)) {
            throw new InvalidArgumentException("Tanda jumlah tidak sesuai untuk pergerakan {$jenis->value}.");
        }
        if ($jenisPenyesuaian !== null && blank($keterangan)) {
            throw new InvalidArgumentException('Alasan penyesuaian wajib diisi.');
        }
    }
}
