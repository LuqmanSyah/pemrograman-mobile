<?php

namespace App\Models;

use App\Enums\Peran;
use Illuminate\Database\Eloquent\Attributes\Fillable;
use Illuminate\Database\Eloquent\Attributes\Hidden;
use Illuminate\Database\Eloquent\Attributes\Table;
use Illuminate\Database\Eloquent\Casts\Attribute;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\HasMany;
use Illuminate\Support\Facades\Hash;

/**
 * Akun aplikasi Android (kasir/pemilik). Tabel `users` dibuat dan dimigrasi
 * oleh Alembic (FastAPI), jadi TIDAK ada migrasi Laravel untuk tabel ini.
 *
 * Password diisi lewat atribut virtual `password`; yang tersimpan hanya
 * `password_hash` (Argon2id) yang juga diverifikasi FastAPI saat login.
 */
#[Table('users')]
#[Fillable(['nama', 'email', 'peran', 'aktif', 'password'])]
#[Hidden(['password_hash'])]
class Pengguna extends Model
{
    protected function casts(): array
    {
        return [
            'peran' => Peran::class,
            'aktif' => 'boolean',
            'login_terakhir' => 'datetime',
        ];
    }

    /**
     * Hash Argon2id (US-02 KP 6). Driver ditulis eksplisit agar tidak
     * bergantung pada HASH_DRIVER panel: FastAPI hanya menerima hash Argon2.
     */
    public static function hashPassword(string $password): string
    {
        return Hash::driver('argon2id')->make($password);
    }

    protected function password(): Attribute
    {
        return Attribute::make(
            set: fn (string $value) => ['password_hash' => self::hashPassword($value)],
        );
    }

    /** FastAPI mencocokkan email dalam huruf kecil, jadi disimpan huruf kecil. */
    protected function email(): Attribute
    {
        return Attribute::make(
            set: fn (string $value) => mb_strtolower(trim($value)),
        );
    }

    public function transaksi(): HasMany
    {
        return $this->hasMany(Transaksi::class, 'kasir_id');
    }

    public function isSistem(): bool
    {
        return $this->peran === Peran::Sistem;
    }

    /** Akun yang sudah punya transaksi hanya boleh dinonaktifkan (US-02 KP 4). */
    public function bisaDihapus(): bool
    {
        return ! $this->isSistem() && ! $this->transaksi()->exists();
    }
}
