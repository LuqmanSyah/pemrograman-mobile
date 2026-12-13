<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Attributes\Table;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

/**
 * Baris transaksi. Tabel milik Alembic (revisi 0002); ditulis API. Untuk saat
 * ini panel hanya membacanya (produk pernah terjual, jumlah terjual).
 */
#[Table('transaksi_item')]
class TransaksiItem extends Model
{
    public $timestamps = false;

    protected function casts(): array
    {
        return [
            'jumlah' => 'integer',
            'harga' => 'integer',
            'subtotal' => 'integer',
        ];
    }

    public function transaksi(): BelongsTo
    {
        return $this->belongsTo(Transaksi::class);
    }

    public function produk(): BelongsTo
    {
        return $this->belongsTo(Produk::class);
    }
}
