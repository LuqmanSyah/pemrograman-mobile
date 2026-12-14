<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Attributes\Fillable;
use Illuminate\Database\Eloquent\Attributes\Table;
use Illuminate\Database\Eloquent\Model;

/**
 * Pengaturan prediksi (US-25). Tabel milik Alembic (revisi 0001), satu baris
 * id = 1. FastAPI dan worker membaca nilainya setiap kali dipakai, jadi
 * perubahan faktor pengaman langsung berlaku tanpa melatih ulang.
 */
#[Table('pengaturan')]
#[Fillable(['faktor_pengaman', 'jam_pelatihan', 'hari_tutup'])]
class Pengaturan extends Model
{
    public const CREATED_AT = null;

    public $incrementing = false;

    protected function casts(): array
    {
        return [
            'faktor_pengaman' => 'float',
            'hari_tutup' => 'array',
        ];
    }

    public static function satu(): self
    {
        // Baris id = 1 dibuat revisi Alembic 0001.
        return static::query()->findOrFail(1);
    }
}
