<?php

namespace Tests\Feature;

use App\Models\Kategori;
use App\Models\Produk;
use Database\Seeders\KategoriContohSeeder;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Tests\Concerns\MembuatDataUji;
use Tests\TestCase;

/** Seeder kategori contoh untuk produk hasil impor dataset. */
class KategoriContohSeederTest extends TestCase
{
    use DatabaseTransactions;
    use MembuatDataUji;

    private function produkImpor(string $nama, Kategori $kategori): Produk
    {
        $produk = Produk::firstOrCreate(['nama' => $nama], ['kategori_id' => $kategori->id, 'harga' => 10000]);
        $produk->update(['kategori_id' => $kategori->id, 'umur_simpan_hari' => 1]);

        return $produk;
    }

    public function test_memindahkan_produk_impor_tanpa_menimpa_pilihan_admin(): void
    {
        $belum = Kategori::firstOrCreate(['nama' => Kategori::BELUM_DIKATEGORIKAN], ['urutan' => 999]);
        $croissant = $this->produkImpor('CROISSANT', $belum);
        $kopi = $this->produkImpor('CAFE OU EAU', $belum);
        $triangles = $this->produkImpor('TRIANGLES', $belum);
        $pilihanAdmin = $this->buatKategori(['nama' => 'Pilihan Admin Uji']);
        $baguette = $this->produkImpor('BAGUETTE', $pilihanAdmin);

        $this->seed(KategoriContohSeeder::class);
        $this->seed(KategoriContohSeeder::class);

        $this->assertSame('Pastri', $croissant->refresh()->kategori->nama);
        $this->assertSame(1, $croissant->umur_simpan_hari);
        $this->assertSame('Minuman', $kopi->refresh()->kategori->nama);
        $this->assertSame(30, $kopi->umur_simpan_hari);
        $this->assertSame($belum->id, $triangles->refresh()->kategori_id);
        $this->assertSame($pilihanAdmin->id, $baguette->refresh()->kategori_id);
        $this->assertSame(1, Kategori::where('nama', 'Pastri')->count());
    }
}
