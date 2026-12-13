<?php

namespace App\Exceptions;

use App\Models\Produk;
use RuntimeException;

/**
 * Perubahan stok ditolak karena akan membuat stok negatif (US-16 KP 3,
 * NFR-07). Dilempar LayananStok setelah baris produk dikunci, sehingga
 * angka stok di pesannya adalah stok terbaru.
 */
class StokTidakCukup extends RuntimeException
{
    public function __construct(
        public readonly Produk $produk,
        public readonly int $diminta,
    ) {
        parent::__construct(
            "Stok {$produk->nama} tinggal {$produk->stok}, tidak cukup untuk dikurangi {$diminta}."
        );
    }
}
