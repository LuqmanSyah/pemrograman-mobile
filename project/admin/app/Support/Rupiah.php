<?php

namespace App\Support;

/** Format uang tampilan, mis. Rp12.500 (NFR-09). Basis data menyimpan bilangan bulat rupiah. */
final class Rupiah
{
    public static function format(int|float|null $nilai): string
    {
        if ($nilai === null) {
            return '–';
        }
        $tanda = $nilai < 0 ? '−' : '';

        return $tanda.'Rp'.number_format(abs($nilai), 0, ',', '.');
    }
}
