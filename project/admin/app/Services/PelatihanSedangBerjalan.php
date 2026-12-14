<?php

namespace App\Services;

use RuntimeException;

/** 409 dari POST /internal/model/latih: sudah ada pelatihan antre atau berjalan. */
class PelatihanSedangBerjalan extends RuntimeException
{
    public function __construct(string $pesan, public readonly ?int $modelVersiId = null)
    {
        parent::__construct($pesan);
    }
}
