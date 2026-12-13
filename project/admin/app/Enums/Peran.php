<?php

namespace App\Enums;

use Filament\Support\Contracts\HasColor;
use Filament\Support\Contracts\HasLabel;

/** Sama dengan enum Peran di backend/app/models.py (kolom users.peran). */
enum Peran: string implements HasColor, HasLabel
{
    case Kasir = 'kasir';
    case Pemilik = 'pemilik';
    // Akun "Data Historis" pemilik transaksi impor; tidak bisa dipilih di form.
    case Sistem = 'sistem';

    public function getLabel(): string
    {
        return match ($this) {
            self::Kasir => 'Kasir',
            self::Pemilik => 'Pemilik',
            self::Sistem => 'Sistem',
        };
    }

    public function getColor(): string
    {
        return match ($this) {
            self::Pemilik => 'primary',
            self::Kasir => 'gray',
            self::Sistem => 'warning',
        };
    }

    /** Pilihan peran di form akun (US-02 KP 1). */
    public static function bisaDipilih(): array
    {
        return [
            self::Kasir->value => self::Kasir->getLabel(),
            self::Pemilik->value => self::Pemilik->getLabel(),
        ];
    }
}
