<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Attributes\Fillable;
use Illuminate\Database\Eloquent\Attributes\Table;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\HasMany;

/**
 * Kategori produk (US-04). Tabel milik Alembic (revisi 0001), tanpa migrasi
 * Laravel. `urutan` menentukan urutan filter kategori di aplikasi kasir.
 */
#[Table('kategori')]
#[Fillable(['nama', 'urutan', 'aktif'])]
class Kategori extends Model
{
    /** Kategori bawaan skrip impor (PRD 7) untuk produk hasil impor. */
    public const BELUM_DIKATEGORIKAN = 'Belum dikategorikan';

    protected $attributes = [
        'urutan' => 0,
        'aktif' => true,
    ];

    protected function casts(): array
    {
        return [
            'urutan' => 'integer',
            'aktif' => 'boolean',
        ];
    }

    public function produk(): HasMany
    {
        return $this->hasMany(Produk::class);
    }

    public function scopeAktif(Builder $query): void
    {
        $query->where('aktif', true);
    }

    /** Kategori yang masih dipakai produk hanya bisa dinonaktifkan (US-04 KP 2). */
    public function bisaDihapus(): bool
    {
        return ! $this->produk()->exists();
    }
}
