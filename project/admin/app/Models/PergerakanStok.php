<?php

namespace App\Models;

use App\Enums\JenisPenyesuaian;
use App\Enums\JenisPergerakan;
use Illuminate\Database\Eloquent\Attributes\Table;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

/**
 * Satu baris kartu stok (US-18). Tabel milik Alembic (revisi 0002).
 *
 * Baris ini tidak pernah diubah atau dihapus. Di panel, baris baru hanya
 * dibuat oleh App\Services\LayananStok; karena itu tidak ada atribut fillable.
 */
#[Table('pergerakan_stok')]
class PergerakanStok extends Model
{
    // Tabel hanya punya kolom `waktu`, tanpa created_at/updated_at.
    public $timestamps = false;

    protected function casts(): array
    {
        return [
            'waktu' => 'datetime',
            'jenis' => JenisPergerakan::class,
            'jenis_penyesuaian' => JenisPenyesuaian::class,
            'jumlah' => 'integer',
            'saldo' => 'integer',
        ];
    }

    public function produk(): BelongsTo
    {
        return $this->belongsTo(Produk::class);
    }

    public function transaksi(): BelongsTo
    {
        return $this->belongsTo(Transaksi::class);
    }

    /** Label jenis untuk tabel, mis. "Penyesuaian · Rusak". */
    public function labelJenis(): string
    {
        $label = $this->jenis->getLabel();

        return $this->jenis_penyesuaian ? "{$label} · {$this->jenis_penyesuaian->getLabel()}" : $label;
    }

    /** Kolom Referensi di kartu stok (US-18 KP 1): nomor transaksi atau nama admin. */
    public function referensi(): string
    {
        $bagian = [$this->transaksi?->nomor ?? $this->dicatat_oleh ?? '–'];
        if (filled($this->keterangan)) {
            $bagian[] = $this->keterangan;
        }

        return implode(' · ', $bagian);
    }
}
