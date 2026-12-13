<?php

namespace App\Enums;

use Filament\Support\Contracts\HasColor;
use Filament\Support\Contracts\HasLabel;

/** Sama dengan enum JenisPergerakan di backend/app/models.py (kolom pergerakan_stok.jenis). */
enum JenisPergerakan: string implements HasColor, HasLabel
{
    case Produksi = 'produksi';
    // Termasuk penahanan stok pembayaran non-tunai (ditulis API).
    case Penjualan = 'penjualan';
    // Pembatalan transaksi atau pembayaran gagal.
    case Pengembalian = 'pengembalian';
    case Penyesuaian = 'penyesuaian';

    public function getLabel(): string
    {
        return match ($this) {
            self::Produksi => 'Produksi',
            self::Penjualan => 'Penjualan',
            self::Pengembalian => 'Pengembalian',
            self::Penyesuaian => 'Penyesuaian',
        };
    }

    public function getColor(): string
    {
        return match ($this) {
            self::Produksi => 'success',
            self::Penjualan => 'gray',
            self::Pengembalian => 'info',
            self::Penyesuaian => 'warning',
        };
    }
}
