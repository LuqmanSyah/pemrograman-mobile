<?php

namespace Tests\Feature;

use App\Enums\JenisPenyesuaian;
use App\Enums\JenisPergerakan;
use App\Filament\Pages\KartuStok;
use App\Filament\Pages\Produksi;
use App\Filament\Pages\SisaAkhirHari;
use App\Filament\Resources\PenyesuaianStoks\Pages\ManagePenyesuaianStoks;
use App\Models\PergerakanStok;
use App\Services\LayananStok;
use Filament\Forms\Components\Repeater;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Facades\DB;
use Livewire\Livewire;
use Tests\Concerns\MembuatDataUji;
use Tests\TestCase;

/** US-15 sampai US-18 dan UAT-03: halaman stok di panel. */
class HalamanStokTest extends TestCase
{
    use DatabaseTransactions;
    use MembuatDataUji;

    private \Closure $kembalikanRepeater;

    protected function setUp(): void
    {
        parent::setUp();
        $this->masukSebagaiAdmin();
        // Kunci item repeater menjadi 0, 1, 2, ... agar mudah diisi di tes.
        $this->kembalikanRepeater = Repeater::fake();
    }

    protected function tearDown(): void
    {
        ($this->kembalikanRepeater)();
        parent::tearDown();
    }

    public function test_semua_halaman_stok_bisa_dibuka(): void
    {
        $produk = $this->buatProduk(stok: 3);

        $this->get('/admin/produksi')->assertOk()->assertSee('Simpan produksi');
        $this->get('/admin/penyesuaian-stok')->assertOk()->assertSee('Buat penyesuaian');
        $this->get('/admin/sisa-akhir-hari')->assertOk()->assertSee('Simpan sisa');
        $this->get("/admin/kartu-stok?produk={$produk->id}")->assertOk()->assertSee('Saldo akhir');
    }

    // ----- Produksi (US-15) -----

    public function test_produksi_banyak_baris_masuk_ke_stok_dan_kartu_stok(): void
    {
        $a = $this->buatProduk();
        $b = $this->buatProduk();

        Livewire::test(Produksi::class)
            ->fillForm(['baris' => [
                ['produk_id' => $a->id, 'jumlah' => 62],
                ['produk_id' => $b->id, 'jumlah' => 55],
            ]])
            ->call('simpan')
            ->assertHasNoFormErrors()
            ->assertNotified('Produksi tersimpan');

        $this->assertSame(62, $a->fresh()->stok);
        $this->assertSame(55, $b->fresh()->stok);
        $baris = $a->pergerakanStok()->sole();
        $this->assertSame(JenisPergerakan::Produksi, $baris->jenis);
        $this->assertSame('Admin Uji', $baris->dicatat_oleh);
        $this->assertTrue($baris->waktu->isToday());
    }

    public function test_jumlah_produksi_harus_lebih_dari_nol(): void
    {
        $produk = $this->buatProduk();

        Livewire::test(Produksi::class)
            ->fillForm(['baris' => [['produk_id' => $produk->id, 'jumlah' => 0]]])
            ->call('simpan')
            ->assertHasFormErrors(['baris.0.jumlah' => 'min']);

        $this->assertSame(0, $produk->fresh()->stok);
    }

    public function test_produk_yang_sama_tidak_boleh_dua_baris(): void
    {
        $produk = $this->buatProduk();

        Livewire::test(Produksi::class)
            ->fillForm(['baris' => [
                ['produk_id' => $produk->id, 'jumlah' => 3],
                ['produk_id' => $produk->id, 'jumlah' => 4],
            ]])
            ->call('simpan')
            // Ditolak oleh distinct() atau oleh opsi yang dinonaktifkan di baris kedua.
            ->assertHasFormErrors(['baris.1.produk_id']);

        $this->assertSame(0, $produk->pergerakanStok()->count());
    }

    public function test_produk_nonaktif_tidak_bisa_diproduksi(): void
    {
        $produk = $this->buatProduk(['aktif' => false]);

        Livewire::test(Produksi::class)
            ->fillForm(['baris' => [['produk_id' => $produk->id, 'jumlah' => 3]]])
            ->call('simpan')
            ->assertHasFormErrors(['baris.0.produk_id' => 'in']);
    }

    // ----- Penyesuaian stok (US-16) -----

    public function test_penyesuaian_rusak_mengurangi_stok(): void
    {
        $produk = $this->buatProduk(stok: 6);

        Livewire::test(ManagePenyesuaianStoks::class)
            ->callAction('buatPenyesuaian', data: [
                'produk_id' => $produk->id,
                'jenis' => 'rusak',
                'jumlah' => 2,
                'alasan' => 'Kemasan rusak',
            ])
            ->assertHasNoFormErrors()
            ->assertNotified('Penyesuaian tersimpan');

        $this->assertSame(4, $produk->fresh()->stok);
        $baris = $produk->pergerakanStok()->orderByDesc('id')->first();
        $this->assertSame(JenisPenyesuaian::Rusak, $baris->jenis_penyesuaian);
        $this->assertSame(-2, $baris->jumlah);
        $this->assertSame('Kemasan rusak', $baris->keterangan);
    }

    public function test_koreksi_tambah_dan_kurang(): void
    {
        $produk = $this->buatProduk(stok: 5);

        Livewire::test(ManagePenyesuaianStoks::class)
            ->callAction('buatPenyesuaian', data: [
                'produk_id' => $produk->id, 'jenis' => 'koreksi_tambah', 'jumlah' => 3, 'alasan' => 'Hitung fisik',
            ])
            ->callAction('buatPenyesuaian', data: [
                'produk_id' => $produk->id, 'jenis' => 'koreksi_kurang', 'jumlah' => 1, 'alasan' => 'Hitung fisik',
            ])
            ->assertHasNoFormErrors();

        $this->assertSame(7, $produk->fresh()->stok);
        $this->assertSaldoSamaDenganStok($produk);
    }

    public function test_alasan_wajib_diisi(): void
    {
        $produk = $this->buatProduk(stok: 5);

        Livewire::test(ManagePenyesuaianStoks::class)
            ->callAction('buatPenyesuaian', data: [
                'produk_id' => $produk->id, 'jenis' => 'rusak', 'jumlah' => 1, 'alasan' => '',
            ])
            ->assertHasFormErrors(['alasan' => 'required']);

        $this->assertSame(5, $produk->fresh()->stok);
    }

    public function test_penyesuaian_yang_membuat_stok_negatif_ditolak_di_form(): void
    {
        $produk = $this->buatProduk(stok: 3);

        Livewire::test(ManagePenyesuaianStoks::class)
            ->callAction('buatPenyesuaian', data: [
                'produk_id' => $produk->id, 'jenis' => 'koreksi_kurang', 'jumlah' => 4, 'alasan' => 'Hitung fisik',
            ])
            ->assertHasFormErrors(['jumlah' => 'max']);

        $this->assertSame(3, $produk->fresh()->stok);
        $this->assertSame(1, $produk->pergerakanStok()->count());
    }

    public function test_daftar_penyesuaian_tidak_menampilkan_pergerakan_lain(): void
    {
        $produk = $this->buatProduk(stok: 5);
        $produksi = $produk->pergerakanStok()->sole();
        $rusak = app(LayananStok::class)->sesuaikan($produk->id, JenisPenyesuaian::Rusak, -1, 'Jatuh', 'Admin Uji');

        Livewire::test(ManagePenyesuaianStoks::class)
            ->assertCanSeeTableRecords([$rusak])
            ->assertCanNotSeeTableRecords([$produksi])
            ->set('activeTab', 'sisa')
            ->assertCanNotSeeTableRecords([$rusak]);
    }

    // ----- Sisa akhir hari (US-17) -----

    public function test_sisa_akhir_hari_hanya_produk_umur_satu_hari_yang_berstok(): void
    {
        $tampil = $this->buatProduk(['nama' => 'Croissant Uji', 'harga' => 15000], stok: 5);
        $habis = $this->buatProduk(['nama' => 'Banette Uji']);
        $tahanLama = $this->buatProduk(['nama' => 'Cookie Uji', 'umur_simpan_hari' => 5], stok: 9);

        $halaman = Livewire::test(SisaAkhirHari::class);
        $baris = collect($halaman->get('data.baris'));

        $this->assertContains($tampil->id, $baris->pluck('produk_id'));
        $this->assertNotContains($habis->id, $baris->pluck('produk_id'));
        $this->assertNotContains($tahanLama->id, $baris->pluck('produk_id'));
        // Jumlah sisa terisi sama dengan stok (US-17 KP 2).
        $this->assertSame(5, $baris->firstWhere('produk_id', $tampil->id)['jumlah']);
    }

    public function test_sisa_akhir_hari_mengurangi_stok_sebagai_penyesuaian_sisa(): void
    {
        $a = $this->buatProduk(['nama' => 'Croissant Uji'], stok: 5);
        $b = $this->buatProduk(['nama' => 'Baguette Uji'], stok: 3);

        $halaman = Livewire::test(SisaAkhirHari::class);
        $baris = collect($halaman->get('data.baris'))
            ->map(fn (array $r) => $r['produk_id'] === $a->id ? [...$r, 'jumlah' => 4] : $r)
            ->all();

        $halaman->fillForm(['baris' => $baris])
            ->call('simpan')
            ->assertHasNoFormErrors()
            ->assertNotified('Sisa akhir hari tersimpan');

        $this->assertSame(1, $a->fresh()->stok);
        $this->assertSame(0, $b->fresh()->stok);
        $sisa = $a->pergerakanStok()->orderByDesc('id')->first();
        $this->assertSame(JenisPergerakan::Penyesuaian, $sisa->jenis);
        $this->assertSame(JenisPenyesuaian::Sisa, $sisa->jenis_penyesuaian);
        $this->assertSame(-4, $sisa->jumlah);
        // Setelah disimpan, daftar dimuat ulang dari stok terbaru.
        $this->assertSame(1, collect($halaman->get('data.baris'))->firstWhere('produk_id', $a->id)['jumlah']);
    }

    public function test_sisa_melebihi_stok_ditolak(): void
    {
        $produk = $this->buatProduk(['nama' => 'Croissant Uji'], stok: 2);

        $halaman = Livewire::test(SisaAkhirHari::class);
        $baris = collect($halaman->get('data.baris'))
            ->map(fn (array $r) => $r['produk_id'] === $produk->id ? [...$r, 'jumlah' => 3] : $r);
        $indeks = $baris->search(fn (array $r) => $r['produk_id'] === $produk->id);

        $halaman->fillForm(['baris' => $baris->all()])
            ->call('simpan')
            ->assertHasFormErrors(["baris.{$indeks}.jumlah" => 'max']);

        $this->assertSame(2, $produk->fresh()->stok);
    }

    public function test_stok_berubah_setelah_halaman_dibuka_tidak_menyimpan_apa_pun(): void
    {
        $a = $this->buatProduk(['nama' => 'Croissant Uji'], stok: 5);
        $b = $this->buatProduk(['nama' => 'Baguette Uji'], stok: 3);
        $halaman = Livewire::test(SisaAkhirHari::class);

        // Kasir menjual 2 Croissant sebelum admin menekan Simpan sisa.
        $this->jualTunai($a, 2);

        $halaman->call('simpan')->assertNotified('Sisa tidak disimpan');

        $this->assertSame(3, $a->fresh()->stok);
        $this->assertSame(3, $b->fresh()->stok);
        $this->assertSaldoSamaDenganStok($a);
        $this->assertSaldoSamaDenganStok($b);
    }

    // ----- Kartu stok (US-18, KS-3) dan UAT-03 -----

    public function test_uat_03_produksi_jual_sisa_di_kartu_stok(): void
    {
        $produk = $this->buatProduk(['nama' => 'Croissant Uji']);

        Livewire::test(Produksi::class)
            ->fillForm(['baris' => [['produk_id' => $produk->id, 'jumlah' => 10]]])
            ->call('simpan')
            ->assertHasNoFormErrors();
        $this->jualTunai($produk->fresh(), 3);
        Livewire::test(SisaAkhirHari::class)->call('simpan')->assertHasNoFormErrors();

        $this->assertSame(0, $produk->fresh()->stok);

        $pergerakan = PergerakanStok::where('produk_id', $produk->id)->orderBy('id')->get();
        $this->assertSame([10, 7, 0], $pergerakan->pluck('saldo')->all());

        $kartu = Livewire::withQueryParams(['produk' => $produk->id])->test(KartuStok::class);
        $kartu->assertCanSeeTableRecords($pergerakan->reverse()->values(), inOrder: true)
            ->assertSee('UJI-')
            ->assertSee('Admin Uji · Sisa akhir hari')
            ->assertDontSee('berbeda dengan stok produk');
        $this->assertSame(['awal' => 0, 'masuk' => 10, 'keluar' => -10, 'akhir' => 0], $kartu->instance()->ringkasan());
    }

    public function test_kartu_stok_menghitung_saldo_awal_dari_sebelum_rentang(): void
    {
        $produk = $this->buatProduk(stok: 8);
        // Geser produksi awal ke 10 hari lalu, lalu tambah pergerakan hari ini.
        $produk->pergerakanStok()->update(['waktu' => now()->subDays(10)]);
        app(LayananStok::class)->sesuaikan($produk->id, JenisPenyesuaian::Rusak, -3, 'Jatuh', 'Admin Uji');

        $kartu = Livewire::withQueryParams(['produk' => $produk->id])->test(KartuStok::class);

        $this->assertSame(['awal' => 8, 'masuk' => 0, 'keluar' => -3, 'akhir' => 5], $kartu->instance()->ringkasan());
        $kartu->assertCountTableRecords(1);
    }

    public function test_kartu_stok_memperingatkan_bila_saldo_berbeda_dengan_stok(): void
    {
        $produk = $this->buatProduk(stok: 4);
        // Perubahan stok tanpa kartu stok (melanggar KS-3) harus terlihat.
        DB::table('produk')->where('id', $produk->id)->update(['stok' => 6]);

        Livewire::withQueryParams(['produk' => $produk->id])
            ->test(KartuStok::class)
            ->assertSee('Saldo akhir kartu stok (4) berbeda dengan stok produk (6).');
    }
}
