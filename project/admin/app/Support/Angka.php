<?php

namespace App\Support;

use Illuminate\Support\Carbon;

/** Format angka, persen, dan tanggal tampilan panel (koma desimal, NFR-09). */
final class Angka
{
    public static function bulat(int|float|null $nilai): string
    {
        return $nilai === null ? '–' : number_format($nilai, 0, ',', '.');
    }

    public static function desimal(int|float|null $nilai, int $digit = 1): string
    {
        return $nilai === null ? '–' : number_format($nilai, $digit, ',', '.');
    }

    /** 0,244 → "24,4%". */
    public static function persen(?float $rasio, int $digit = 1): string
    {
        return $rasio === null ? '–' : number_format($rasio * 100, $digit, ',', '.').'%';
    }

    /** Bias bertanda: +0,4 / −1,2. */
    public static function bertanda(?float $nilai, int $digit = 2): string
    {
        if ($nilai === null) {
            return '–';
        }
        $tanda = $nilai > 0 ? '+' : ($nilai < 0 ? '−' : '');

        return $tanda.number_format(abs($nilai), $digit, ',', '.');
    }

    /** Rupiah ringkas untuk total besar: Rp21,1 jt. */
    public static function rupiahRingkas(int|float|null $nilai): string
    {
        if ($nilai === null) {
            return '–';
        }
        if (abs($nilai) >= 1_000_000) {
            return 'Rp'.number_format($nilai / 1_000_000, 1, ',', '.').' jt';
        }

        return Rupiah::format($nilai);
    }

    public static function tanggal(Carbon|string|null $t, string $format = 'j M Y'): string
    {
        return $t === null ? '–' : Carbon::parse($t)->translatedFormat($format);
    }
}
