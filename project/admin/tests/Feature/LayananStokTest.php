<?php

namespace Tests\Feature;

use App\Enums\JenisPenyesuaian;
use App\Enums\JenisPergerakan;
use App\Exceptions\StokTidakCukup;
use App\Models\PergerakanStok;
use App\Services\LayananStok;
use App\Services\PerubahanStok;
use Illuminate\Database\Eloquent\ModelNotFoundException;
use Illuminate\Database\QueryException;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Facades\DB;
use InvalidArgumentException;
use Tests\Concerns\MembuatDataUji;
use Tests\TestCase;

/** DESAIN-TEKNIS 6.2, NFR-07, KS-3: aturan penulisan stok dari panel. */
class LayananStokTest extends TestCase
{
    use DatabaseTransactions;
    use MembuatDataUji;

    private LayananStok $layanan;

    protected function setUp(): void
    {
        parent::setUp();
        $this->layanan = app(LayananStok::class);
    }

    public function test_produksi_menambah_stok_dan_satu_baris_kartu_stok(): void
    {
        $produk = $this->buatProduk();

        $hasil = $this->layanan->catatProduksi([$produk->id => 10], 'Admin Uji');

        $this->assertSame(10, $produk->fresh()->stok);
        $this->assertCount(1, $hasil);
        $baris = $produk->pergerakanStok()->sole();
        $this->assertSame(JenisPergerakan::Produksi, $baris->jenis);
        $this->assertNull($baris->jenis_penyesuaian);
        $this->assertSame(10, $baris->jumlah);
        $this->assertSame(10, $baris->saldo);
        $this->assertSame('Admin Uji', $baris->dicatat_oleh);
        $this->assertNotNull($baris->waktu);
    }

    public function test_produksi_banyak_produk_sekaligus(): void
    {
        $a = $this->buatProduk();
        $b = $this->buatProduk();

        $this->layanan->catatProduksi([$b->id => 4, $a->id => 7], 'Admin Uji');

        $this->assertSame(7, $a->fresh()->stok);
        $this->assertSame(4, $b->fresh()->stok);
        $this->assertSaldoSamaDenganStok($a);
        $this->assertSaldoSamaDenganStok($b);
    }

    public function test_penyesuaian_mengurangi_stok_dan_menyimpan_alasan(): void
    {
        $produk = $this->buatProduk(stok: 6);

        $baris = $this->layanan->sesuaikan($produk->id, JenisPenyesuaian::Rusak, -2, 'Kemasan rusak', 'Admin Uji');

        $this->assertSame(4, $produk->fresh()->stok);
        $this->assertSame(JenisPergerakan::Penyesuaian, $baris->jenis);
        $this->assertSame(JenisPenyesuaian::Rusak, $baris->jenis_penyesuaian);
        $this->assertSame(-2, $baris->jumlah);
        $this->assertSame(4, $baris->saldo);
        $this->assertSame('Kemasan rusak', $baris->keterangan);
    }

    public function test_koreksi_boleh_menambah_stok(): void
    {
        $produk = $this->buatProduk(stok: 3);

        $this->layanan->sesuaikan($produk->id, JenisPenyesuaian::Koreksi, 2, 'Hitung fisik', 'Admin Uji');

        $this->assertSame(5, $produk->fresh()->stok);
        $this->assertSaldoSamaDenganStok($produk);
    }

    public function test_stok_tidak_boleh_negatif(): void
    {
        $produk = $this->buatProduk(stok: 3);

        try {
            $this->layanan->sesuaikan($produk->id, JenisPenyesuaian::Koreksi, -4, 'Hitung fisik', 'Admin Uji');
            $this->fail('Penyesuaian yang membuat stok negatif seharusnya ditolak');
        } catch (StokTidakCukup $e) {
            $this->assertSame(4, $e->diminta);
            $this->assertStringContainsString('tinggal 3', $e->getMessage());
        }

        // Stok dan kartu stok tidak berubah.
        $this->assertSame(3, $produk->fresh()->stok);
        $this->assertSame(1, $produk->pergerakanStok()->count());
    }

    public function test_stok_boleh_tepat_nol(): void
    {
        $produk = $this->buatProduk(stok: 3);

        $this->layanan->sesuaikan($produk->id, JenisPenyesuaian::Sisa, -3, 'Sisa akhir hari', 'Admin Uji');

        $this->assertSame(0, $produk->fresh()->stok);
        $this->assertSaldoSamaDenganStok($produk);
    }

    public function test_satu_baris_gagal_membatalkan_semua_baris(): void
    {
        $cukup = $this->buatProduk(stok: 5);
        $kurang = $this->buatProduk(stok: 1);

        try {
            $this->layanan->catatSisaAkhirHari([$cukup->id => 5, $kurang->id => 2], 'Admin Uji');
            $this->fail('Sisa melebihi stok seharusnya ditolak');
        } catch (StokTidakCukup $e) {
            $this->assertTrue($e->produk->is($kurang));
        }

        // Baris pertama yang sebenarnya valid ikut dibatalkan.
        $this->assertSame(5, $cukup->fresh()->stok);
        $this->assertSame(1, $cukup->pergerakanStok()->count());
        $this->assertSaldoSamaDenganStok($cukup);
    }

    public function test_sisa_akhir_hari_melewati_jumlah_nol(): void
    {
        $a = $this->buatProduk(stok: 4);
        $b = $this->buatProduk(stok: 2);

        $hasil = $this->layanan->catatSisaAkhirHari([$a->id => 3, $b->id => 0], 'Admin Uji');

        $this->assertCount(1, $hasil);
        $this->assertSame(JenisPenyesuaian::Sisa, $hasil->first()->jenis_penyesuaian);
        $this->assertSame('Sisa akhir hari', $hasil->first()->keterangan);
        $this->assertSame(1, $a->fresh()->stok);
        $this->assertSame(2, $b->fresh()->stok);
    }

    public function test_produk_yang_tidak_ada_ditolak_tanpa_perubahan(): void
    {
        $produk = $this->buatProduk();

        $this->expectException(ModelNotFoundException::class);
        try {
            $this->layanan->catatProduksi([$produk->id => 5, 999999999 => 1], 'Admin Uji');
        } finally {
            $this->assertSame(0, $produk->fresh()->stok);
        }
    }

    public function test_aturan_jenis_dan_tanda_jumlah(): void
    {
        $kasus = [
            'jumlah nol' => fn () => new PerubahanStok(1, JenisPergerakan::Produksi, 0, 'A'),
            'produksi negatif' => fn () => new PerubahanStok(1, JenisPergerakan::Produksi, -1, 'A'),
            'penyesuaian tanpa jenis' => fn () => new PerubahanStok(1, JenisPergerakan::Penyesuaian, -1, 'A', keterangan: 'x'),
            'produksi dengan jenis penyesuaian' => fn () => new PerubahanStok(1, JenisPergerakan::Produksi, 1, 'A', JenisPenyesuaian::Koreksi, 'x'),
            'sisa positif' => fn () => new PerubahanStok(1, JenisPergerakan::Penyesuaian, 1, 'A', JenisPenyesuaian::Sisa, 'x'),
            'rusak positif' => fn () => new PerubahanStok(1, JenisPergerakan::Penyesuaian, 1, 'A', JenisPenyesuaian::Rusak, 'x'),
            'penyesuaian tanpa alasan' => fn () => new PerubahanStok(1, JenisPergerakan::Penyesuaian, -1, 'A', JenisPenyesuaian::Koreksi, ' '),
        ];

        foreach ($kasus as $nama => $buat) {
            try {
                $buat();
                $this->fail("Kasus \"{$nama}\" seharusnya ditolak");
            } catch (InvalidArgumentException) {
                $this->addToAssertionCount(1);
            }
        }
    }

    public function test_check_mysql_menolak_stok_negatif_sebagai_pengaman_terakhir(): void
    {
        $produk = $this->buatProduk(stok: 1);

        $this->expectException(QueryException::class);
        DB::table('produk')->where('id', $produk->id)->update(['stok' => -1]);
    }

    public function test_saldo_kartu_stok_selalu_sama_dengan_stok_produk(): void
    {
        // Rangkaian UAT-03: produksi 10, jual 3 tunai, sisa 7.
        $produk = $this->buatProduk();

        $this->layanan->catatProduksi([$produk->id => 10], 'Admin Uji');
        $this->assertSaldoSamaDenganStok($produk);
        $this->jualTunai($produk->fresh(), 3);
        $this->assertSaldoSamaDenganStok($produk);
        $this->layanan->catatSisaAkhirHari([$produk->id => 7], 'Admin Uji');
        $this->assertSaldoSamaDenganStok($produk);

        $this->assertSame(0, $produk->fresh()->stok);
        $this->assertSame(
            [10, 7, 0],
            PergerakanStok::where('produk_id', $produk->id)->orderBy('id')->pluck('saldo')->all(),
        );
    }
}
