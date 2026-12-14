<?php

namespace App\Enums;

use Filament\Support\Contracts\HasColor;
use Filament\Support\Contracts\HasLabel;

/** Sama dengan enum StatusPelatihan di backend/app/models.py (kolom model_versi.status). */
enum StatusPelatihan: string implements HasColor, HasLabel
{
    case Antre = 'antre';
    case Berjalan = 'berjalan';
    case Selesai = 'selesai';
    case Gagal = 'gagal';

    public function getLabel(): string
    {
        return match ($this) {
            self::Antre => 'Antre',
            self::Berjalan => 'Berjalan',
            self::Selesai => 'Selesai',
            self::Gagal => 'Gagal',
        };
    }

    public function getColor(): string
    {
        return match ($this) {
            self::Antre => 'gray',
            self::Berjalan => 'info',
            self::Selesai => 'success',
            self::Gagal => 'danger',
        };
    }

    public function sedangDiproses(): bool
    {
        return $this === self::Antre || $this === self::Berjalan;
    }
}
