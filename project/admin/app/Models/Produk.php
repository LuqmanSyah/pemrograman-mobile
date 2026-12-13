<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Attributes\Fillable;
use Illuminate\Database\Eloquent\Attributes\Table;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;
use Illuminate\Database\Eloquent\Relations\HasMany;
use Illuminate\Support\Facades\Storage;

/**
 * Produk (US-05). Tabel milik Alembic (revisi 0001), tanpa migrasi Laravel.
 *
 * `stok` sengaja tidak fillable: stok hanya berubah lewat LayananStok, yang
 * selalu menambah satu baris kartu stok (KS-3).
 *
 * `foto` berisi path relatif di disk `public` (mis. `produk/01JF....webp`).
 * Folder disk itu di-mount ke container API sebagai /media, sehingga FastAPI
 * membentuk URL `<API_URL>/media/<foto>`.
 */
#[Table('produk')]
#[Fillable(['nama', 'kategori_id', 'harga', 'umur_simpan_hari', 'foto', 'aktif'])]
class Produk extends Model
{
    public const DISK_FOTO = 'public';

    public const FOLDER_FOTO = 'produk';

    protected $attributes = [
        'umur_simpan_hari' => 1,
        'stok' => 0,
        'aktif' => true,
    ];

    protected function casts(): array
    {
        return [
            'harga' => 'integer',
            'umur_simpan_hari' => 'integer',
            'stok' => 'integer',
            'aktif' => 'boolean',
        ];
    }

    protected static function booted(): void
    {
        // Berkas foto lama dihapus saat diganti atau dihapus dari form, dan
        // saat produk dihapus, agar folder bersama tidak berisi berkas yatim.
        static::updated(function (Produk $produk): void {
            $lama = $produk->getOriginal('foto');
            if ($produk->wasChanged('foto') && filled($lama)) {
                Storage::disk(self::DISK_FOTO)->delete($lama);
            }
        });
        static::deleted(function (Produk $produk): void {
            if (filled($produk->foto)) {
                Storage::disk(self::DISK_FOTO)->delete($produk->foto);
            }
        });
    }

    public function kategori(): BelongsTo
    {
        return $this->belongsTo(Kategori::class);
    }

    public function pergerakanStok(): HasMany
    {
        return $this->hasMany(PergerakanStok::class);
    }

    public function transaksiItem(): HasMany
    {
        return $this->hasMany(TransaksiItem::class);
    }

    public function scopeAktif(Builder $query): void
    {
        $query->where('aktif', true);
    }

    /**
     * Produk yang pernah terjual atau punya kartu stok hanya bisa
     * dinonaktifkan (US-05 KP 4). FK RESTRICT di MySQL menjadi pengaman
     * terakhir; pemeriksaan ini membuat tombol Hapus tidak ditawarkan.
     */
    public function bisaDihapus(): bool
    {
        return ! $this->transaksiItem()->exists() && ! $this->pergerakanStok()->exists();
    }
}
