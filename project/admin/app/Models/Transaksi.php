<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Attributes\Table;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

/**
 * Transaksi penjualan. Tabel milik Alembic (revisi 0002). Untuk saat ini hanya
 * dipakai mengecek apakah akun sudah punya transaksi (US-02 KP 4); halaman
 * Transaksi menyusul.
 */
#[Table('transaksi')]
class Transaksi extends Model
{
    protected function casts(): array
    {
        return [
            'waktu' => 'datetime',
            'dibatalkan_pada' => 'datetime',
        ];
    }

    public function kasir(): BelongsTo
    {
        return $this->belongsTo(Pengguna::class, 'kasir_id');
    }
}
