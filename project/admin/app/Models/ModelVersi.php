<?php

namespace App\Models;

use App\Enums\MetodePrediksi;
use App\Enums\StatusPelatihan;
use Illuminate\Database\Eloquent\Attributes\Table;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Database\Eloquent\Model;

/**
 * Satu pelatihan model (US-23, US-24). Tabel milik Alembic (revisi 0003, 0005
 * dan 0006). Panel hanya membaca; baris dibuat lewat POST /internal/model/latih
 * atau jadwal worker, dan diisi worker.
 *
 * @property StatusPelatihan $status
 * @property array<string, mixed>|null $metrik
 */
#[Table('model_versi')]
class ModelVersi extends Model
{
    protected function casts(): array
    {
        return [
            'status' => StatusPelatihan::class,
            'aktif' => 'boolean',
            'mulai_latih' => 'datetime',
            'selesai_latih' => 'datetime',
            'data_mulai' => 'date',
            'data_sampai' => 'date',
            'jumlah_data' => 'integer',
            'parameter' => 'array',
            'metrik' => 'array',
        ];
    }

    public static function aktif(): ?self
    {
        return static::query()->where('aktif', true)->first();
    }

    /** Pelatihan yang masih antre atau berjalan (paling banyak satu, revisi 0005). */
    public static function sedangDiproses(): ?self
    {
        return static::query()->whereIn('status', [StatusPelatihan::Antre, StatusPelatihan::Berjalan])->first();
    }

    public function scopeTerbaru(Builder $query): void
    {
        $query->orderByDesc('id');
    }

    public function getVersiAttribute(): string
    {
        return "v{$this->nomor}";
    }

    public function wapeModel(): ?float
    {
        return $this->metrik['ks1']['wape_model'] ?? null;
    }

    public function wapePembanding(): ?float
    {
        return $this->metrik['ks1']['wape_pembanding_terbaik'] ?? null;
    }

    public function pembandingTerbaik(): ?MetodePrediksi
    {
        return MetodePrediksi::tryFrom($this->metrik['ks1']['pembanding_terbaik'] ?? '');
    }

    /** Teks pemicu untuk riwayat, mis. "Manual (Admin)" atau "Terjadwal". */
    public function labelPemicu(): string
    {
        if ($this->pemicu === 'terjadwal') {
            return 'Terjadwal';
        }

        return filled($this->dipicu_oleh) ? "Manual ({$this->dipicu_oleh})" : 'Manual';
    }
}
