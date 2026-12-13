<?php

namespace App\Enums;

use Filament\Support\Contracts\HasColor;
use Filament\Support\Contracts\HasLabel;

/** Sama dengan enum JenisPenyesuaian di backend/app/models.py (kolom pergerakan_stok.jenis_penyesuaian). */
enum JenisPenyesuaian: string implements HasColor, HasLabel
{
    // Sisa akhir hari atau produk terbuang (US-17).
    case Sisa = 'sisa';
    case Rusak = 'rusak';
    // Selisih hitungan fisik; satu-satunya jenis yang boleh menambah stok.
    case Koreksi = 'koreksi';

    public function getLabel(): string
    {
        return match ($this) {
            self::Sisa => 'Sisa/terbuang',
            self::Rusak => 'Rusak',
            self::Koreksi => 'Koreksi',
        };
    }

    public function getColor(): string
    {
        return match ($this) {
            self::Sisa => 'warning',
            self::Rusak => 'danger',
            self::Koreksi => 'info',
        };
    }
}
