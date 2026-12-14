<?php

namespace App\Enums;

/** Sama dengan enum MetodePrediksi di backend/app/models.py. */
enum MetodePrediksi: string
{
    case Model = 'model';
    case SeasonalNaive = 'seasonal_naive';
    case RataRata7 = 'rata_rata_7';

    public function label(): string
    {
        return match ($this) {
            self::Model => 'LightGBM',
            self::SeasonalNaive => 'Seasonal naive',
            self::RataRata7 => 'Rata-rata 7 hari',
        };
    }

    /** Label kolom Metode di tabel prediksi (US-20 KP 3). */
    public function labelPrediksi(): string
    {
        return $this === self::Model ? 'LightGBM' : 'Pembanding: '.strtolower($this->label());
    }
}
