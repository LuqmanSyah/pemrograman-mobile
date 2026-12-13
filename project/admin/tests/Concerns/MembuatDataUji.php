<?php

namespace Tests\Concerns;

use App\Models\Admin;
use App\Models\Kategori;
use App\Models\Pengguna;
use App\Models\Produk;
use App\Services\LayananStok;
use Illuminate\Support\Facades\DB;

/**
 * Pembuat data uji bersama. Semua data dibuat di MySQL compose dan dibatalkan
 * oleh DatabaseTransactions setelah tiap tes. Nama memakai akhiran "Uji" agar
 * tidak bentrok dengan data impor (nama produk dan kategori unik).
 */
trait MembuatDataUji
{
    protected Admin $admin;

    protected function masukSebagaiAdmin(): Admin
    {
        $this->admin = Admin::create([
            'name' => 'Admin Uji',
            'email' => 'admin-uji@pos.test',
            'password' => 'Rahasia123',
        ]);
        $this->actingAs($this->admin);

        return $this->admin;
    }

    protected function buatKategori(array $data = []): Kategori
    {
        return Kategori::create([
            'nama' => 'Kategori Uji '.uniqid(),
            'urutan' => 1,
            'aktif' => true,
            ...$data,
        ]);
    }

    protected function buatProduk(array $data = [], int $stok = 0): Produk
    {
        $produk = Produk::create([
            'nama' => 'Produk Uji '.uniqid(),
            'kategori_id' => $data['kategori_id'] ?? $this->buatKategori()->id,
            'harga' => 15000,
            'umur_simpan_hari' => 1,
            'aktif' => true,
            ...$data,
        ]);

        if ($stok > 0) {
            app(LayananStok::class)->catatProduksi([$produk->id => $stok], 'Penyiap Uji');
            $produk->refresh();
        }

        return $produk;
    }

    /**
     * Penjualan tunai seperti yang nanti ditulis API di M4 (DESAIN-TEKNIS 6.1):
     * transaksi, item, dan pergerakan penjualan dalam satu transaksi basis data.
     */
    protected function jualTunai(Produk $produk, int $jumlah): int
    {
        return DB::transaction(function () use ($produk, $jumlah): int {
            $kasir = Pengguna::firstOrCreate(
                ['email' => 'kasir-uji@roti.test'],
                ['nama' => 'Kasir Uji', 'peran' => 'kasir', 'aktif' => true, 'password' => 'Kasir12345'],
            );
            $stok = DB::table('produk')->where('id', $produk->id)->lockForUpdate()->value('stok');
            $total = $jumlah * $produk->harga;
            $transaksiId = DB::table('transaksi')->insertGetId([
                'nomor' => 'UJI-'.uniqid(),
                'kasir_id' => $kasir->id,
                'waktu' => now(),
                'total' => $total,
                'metode' => 'tunai',
                'status' => 'lunas',
                'uang_diterima' => $total,
                'sumber' => 'aplikasi',
            ]);
            DB::table('transaksi_item')->insert([
                'transaksi_id' => $transaksiId,
                'produk_id' => $produk->id,
                'jumlah' => $jumlah,
                'harga' => $produk->harga,
                'subtotal' => $total,
            ]);
            DB::table('produk')->where('id', $produk->id)->update(['stok' => $stok - $jumlah]);
            DB::table('pergerakan_stok')->insert([
                'produk_id' => $produk->id,
                'waktu' => now(),
                'jenis' => 'penjualan',
                'jumlah' => -$jumlah,
                'saldo' => $stok - $jumlah,
                'transaksi_id' => $transaksiId,
            ]);

            return $transaksiId;
        });
    }

    /** KS-3: saldo baris kartu stok terakhir sama dengan stok produk. */
    protected function assertSaldoSamaDenganStok(Produk $produk): void
    {
        $saldoTerakhir = $produk->pergerakanStok()->orderByDesc('id')->value('saldo') ?? 0;
        $this->assertSame($produk->fresh()->stok, $saldoTerakhir, "Saldo kartu stok {$produk->nama} berbeda dengan stok produk");
    }
}
