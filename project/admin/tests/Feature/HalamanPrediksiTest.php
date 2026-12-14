<?php

namespace Tests\Feature;

use App\Enums\StatusPelatihan;
use App\Filament\Pages\Laporan;
use App\Filament\Pages\Model;
use App\Filament\Pages\PengaturanPrediksi;
use App\Filament\Pages\PrediksiRekomendasi;
use App\Filament\Pages\Produksi;
use App\Models\ModelVersi;
use App\Models\Pengaturan;
use Filament\Actions\Testing\TestAction;
use Filament\Forms\Components\Repeater;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Http\Client\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Http;
use Livewire\Livewire;
use Tests\Concerns\MembuatDataUji;
use Tests\TestCase;

/**
 * Halaman M5 di panel: Dashboard (US-26), Model (US-23/24), Pengaturan
 * (US-25), Prediksi & rekomendasi (US-20/21), Laporan (US-27), dan isi
 * Produksi dari rekomendasi (US-15 KP 2). API FastAPI dipalsukan dengan
 * Http::fake; rumusnya sendiri diuji di pytest.
 */
class HalamanPrediksiTest extends TestCase
{
    use DatabaseTransactions;
    use MembuatDataUji;

    private const URL = 'http://127.0.0.1:9';

    protected function setUp(): void
    {
        parent::setUp();
        $this->masukSebagaiAdmin();
        // Model dan prediksi di basis data pengembangan disembunyikan; semua
        // perubahan dibatalkan DatabaseTransactions.
        DB::table('model_versi')->delete();
    }

    /** Variabel query GraphQL dari badan request (dikirim sebagai objek JSON). */
    private static function variabel(Request $r): array
    {
        return json_decode($r->body(), true)['variables'] ?? [];
    }

    private function produkTerjual(int $id, string $nama, int $unit, int $omzet): array
    {
        return ['produk' => ['id' => $id, 'nama' => $nama], 'unit' => $unit, 'omzet' => $omzet];
    }

    private function dashboardPalsu(): array
    {
        return ['data' => ['dashboard' => [
            'tanggal' => '2026-12-14', 'omzet' => 1284000, 'jumlahTransaksi' => 46, 'rataRataTransaksi' => 27913,
            'jumlahNonTunai' => 13, 'dataSampai' => '2026-12-14T09:41:00',
            'pembanding' => ['tanggal' => '2026-12-07', 'omzet' => 1188000, 'jumlahTransaksi' => 49, 'rataRataTransaksi' => 24245],
            'omzetHarian' => [['tanggal' => '2026-12-13', 'omzet' => 900000, 'jumlahTransaksi' => 30], ['tanggal' => '2026-12-14', 'omzet' => 1284000, 'jumlahTransaksi' => 46]],
            'produkTerlaris' => [$this->produkTerjual(1, 'Croissant Uji', 38, 570000)],
            'metodePembayaran' => [['metode' => 'tunai', 'jumlahTransaksi' => 33, 'omzet' => 900000], ['metode' => 'non_tunai', 'jumlahTransaksi' => 13, 'omzet' => 384000]],
            'berisikoHabis' => [['produk' => ['id' => 2, 'nama' => 'Tartelette Uji'], 'stok' => 6, 'prediksiHariIni' => 20.0, 'sisaPermintaan' => 10.4, 'perkiraanTerjual' => 11, 'selisih' => -5]],
        ]]];
    }

    // ----- Dashboard (US-26, UAT-14) -----

    public function test_dashboard_menampilkan_data_dari_satu_query_graphql_internal(): void
    {
        Http::fake([self::URL.'/internal/graphql' => Http::response($this->dashboardPalsu())]);

        $this->get('/admin')
            ->assertOk()
            ->assertSee('data sampai 09.41 WIB')
            ->assertSee('Rp1.284.000')
            ->assertSee('naik 8% dibanding Sen, 7 Des')
            ->assertSee('turun 3 dibanding Sen, 7 Des')
            ->assertSee('Croissant Uji')
            ->assertSee('Rp570.000')
            ->assertSee('Tartelette Uji')
            ->assertSee('−5');

        // Lima widget, satu query (UAT-14: angka dari resolver yang sama dengan aplikasi).
        Http::assertSentCount(1);
        Http::assertSent(fn (Request $r) => $r->hasHeader('X-Internal-Token', 'token-internal-uji')
            && str_contains($r['query'], 'dashboard')
            && str_contains($r['query'], 'omzetHarian(hari: 30)')
            && str_contains($r['query'], 'berisikoHabis'));
    }

    public function test_dashboard_tetap_terbuka_saat_api_mati(): void
    {
        $this->get('/admin')->assertOk()->assertSee('Data dashboard tidak dapat dimuat dari API');
    }

    // ----- Model (US-23, US-24, UAT-10..12) -----

    private function metrikPalsu(): array
    {
        return [
            'periode_uji' => ['2026-10-17', '2026-12-11'],
            'keseluruhan' => [
                'model' => ['n' => 100, 'mae' => 3.3972, 'bias' => -0.0028, 'wape' => 0.2442],
                'seasonal_naive' => ['n' => 100, 'mae' => 5.0796, 'bias' => 0.1281, 'wape' => 0.3651],
                'rata_rata_7' => ['n' => 100, 'mae' => 5.3637, 'bias' => 0.1279, 'wape' => 0.3855],
            ],
            'ks1' => ['target' => 0.1, 'tercapai' => true, 'perbaikan' => 0.3312, 'wape_model' => 0.2442, 'pembanding_terbaik' => 'seasonal_naive', 'wape_pembanding_terbaik' => 0.3651],
            'ks2' => ['k' => 0.5, 'tercapai' => true, 'pengurangan' => 0.3162, 'pembanding_terbaik' => 'rata_rata_7', 'ringkasan' => [
                'model' => ['unit_sisa' => 10031, 'rp_sisa' => 337904500, 'unit_kurang' => 2241, 'rp_kurang' => 69492500, 'unit_total' => 12272, 'rp_total' => 407397000],
                'rata_rata_7' => ['unit_sisa' => 15449, 'rp_sisa' => 480305000, 'unit_kurang' => 2497, 'rp_kurang' => 75466500, 'unit_total' => 17946, 'rp_total' => 555771500],
            ]],
            'per_produk_semua' => [],
            'produk_dimodelkan' => 52,
            'produk_aktif' => 147,
            'durasi_detik' => 52.3,
            'prediksi_mulai' => '2026-12-14',
        ];
    }

    private function buatVersi(array $data): ModelVersi
    {
        $mv = new ModelVersi;
        $mv->forceFill([
            'status' => StatusPelatihan::Selesai, 'aktif' => false, 'pemicu' => 'terjadwal',
            'nomor' => (int) ModelVersi::max('nomor') + 1, 'created_at' => now(), 'updated_at' => now(), ...$data,
        ])->save();

        return $mv;
    }

    public function test_model_menampilkan_ks1_ks2_dan_riwayat(): void
    {
        $produk = $this->buatProduk(['nama' => 'Croissant Uji']);
        $metrik = $this->metrikPalsu();
        $metrik['per_produk_semua'] = [(string) $produk->id => [
            'model' => ['n' => 50, 'mae' => 7.5, 'bias' => 0.06, 'wape' => 0.2],
            'seasonal_naive' => ['n' => 50, 'mae' => 10.2, 'bias' => 0.1, 'wape' => 0.27],
            'rata_rata_7' => ['n' => 50, 'mae' => 9.7, 'bias' => 0.1, 'wape' => 0.26],
        ]];
        $this->buatVersi(['catatan' => 'Tidak diaktifkan: WAPE model 40% vs pembanding 36%.', 'metrik' => ['ks1' => ['wape_model' => 0.4]]]);
        $this->buatVersi([
            'aktif' => true, 'pemicu' => 'manual', 'dipicu_oleh' => 'Admin Uji',
            'mulai_latih' => '2026-12-14 05:08:29', 'selesai_latih' => '2026-12-14 05:09:23',
            'data_mulai' => '2025-03-15', 'data_sampai' => '2026-12-11', 'jumlah_data' => 41230,
            'metrik' => $metrik, 'parameter' => ['produk_model' => [$produk->id]],
            'catatan' => 'Lolos uji dan diaktifkan.',
        ]);

        $this->get('/admin/model')
            ->assertOk()
            ->assertSee('Model aktif: v2')             // nomor berurutan, bukan id
            ->assertSee('24,4%')                       // WAPE model (KS-1)
            ->assertSee('36,5%')                       // pembanding terbaik
            ->assertSee('33,1% lebih baik dari seasonal naive')
            ->assertSee('41.230 baris produk-hari')
            ->assertSee('52 dari 147 produk aktif')
            ->assertSee('10.031 · Rp337,9 jt')         // KS-2 dalam unit dan rupiah
            ->assertSee('31,6% lebih sedikit daripada rata-rata 7 hari')
            ->assertSee('Croissant Uji')               // metrik per produk
            ->assertSee('Selesai · aktif')
            ->assertSee('Ditolak')
            ->assertSee('Manual (Admin Uji)')
            ->assertDontSee('wire:poll.5s', false);
    }

    public function test_model_memantau_status_selama_pelatihan_berjalan(): void
    {
        $this->buatVersi(['status' => StatusPelatihan::Berjalan, 'pemicu' => 'manual', 'dipicu_oleh' => 'Admin Uji', 'mulai_latih' => now()]);

        $this->get('/admin/model')->assertOk()->assertSee('wire:poll.5s', false)->assertSee('sedang berjalan (dimulai manual (Admin Uji)');
        Livewire::test(Model::class)->assertActionDisabled('latihUlang');
    }

    public function test_latih_ulang_mengantrekan_lewat_api(): void
    {
        Http::fake([self::URL.'/internal/model/latih' => Http::response(['model_versi_id' => 7, 'versi' => 'v3', 'status' => 'antre'], 202)]);

        Livewire::test(Model::class)
            ->callAction('latihUlang')
            ->assertNotified('Pelatihan v3 diantrekan');

        Http::assertSent(fn (Request $r) => $r->method() === 'POST'
            && $r->hasHeader('X-Internal-Token', 'token-internal-uji')
            && $r['dipicu_oleh'] === 'Admin Uji');
    }

    public function test_polling_mulai_langsung_setelah_latih_ulang(): void
    {
        // API sungguhan menyisipkan baris antre sebelum membalas 202.
        Http::fake([self::URL.'/internal/model/latih' => function () {
            $mv = $this->buatVersi(['status' => StatusPelatihan::Antre, 'pemicu' => 'manual', 'dipicu_oleh' => 'Admin Uji']);

            return Http::response(['model_versi_id' => $mv->id, 'versi' => $mv->versi, 'status' => 'antre'], 202);
        }]);

        Livewire::test(Model::class)
            ->assertDontSeeHtml('wire:poll.5s')
            ->callAction('latihUlang')
            ->assertSeeHtml('wire:poll.5s')
            ->assertSee('antre');
    }

    public function test_latih_ulang_saat_sudah_berjalan_ditolak_409(): void
    {
        Http::fake([self::URL.'/internal/model/latih' => Http::response(['detail' => ['pesan' => 'Pelatihan v6 masih berjalan. Tunggu sampai selesai.', 'model_versi_id' => 6]], 409)]);

        Livewire::test(Model::class)
            ->callAction('latihUlang')
            ->assertNotified('Pelatihan belum bisa dimulai');
    }

    // ----- Pengaturan (US-25) -----

    public function test_pengaturan_tersimpan_ke_baris_satu(): void
    {
        Livewire::test(PengaturanPrediksi::class)
            ->fillForm(['faktor_pengaman' => 0.75, 'jam_pelatihan' => '22:00', 'hari_tutup' => ['3', '1']])
            ->call('simpan')
            ->assertHasNoFormErrors()
            ->assertNotified('Pengaturan tersimpan');

        $p = Pengaturan::satu();
        $this->assertSame(0.75, $p->faktor_pengaman);
        $this->assertSame('22:00:00', $p->jam_pelatihan);
        $this->assertSame([1, 3], $p->hari_tutup);
    }

    public function test_pengaturan_menolak_k_di_luar_rentang(): void
    {
        Livewire::test(PengaturanPrediksi::class)
            ->fillForm(['faktor_pengaman' => 2.5])
            ->call('simpan')
            ->assertHasFormErrors(['faktor_pengaman']);
    }

    public function test_pengaturan_menampilkan_contoh_dari_rekomendasi_besok(): void
    {
        Http::fake([self::URL.'/internal/rekomendasi*' => Http::response([
            ['produk_id' => 1, 'nama' => 'Croissant Uji', 'prediksi' => 57.6, 'simpangan_galat' => 7.2, 'jumlah' => 62],
        ])]);

        $this->get('/admin/pengaturan')->assertOk()
            ->assertSee('Contoh untuk Croissant Uji besok')
            ->assertSee('k = 0,50 → 62 pcs')
            ->assertSee('k = 1,00 → 65 pcs');
        Http::assertSent(fn (Request $r) => $r['tanggal'] === today()->addDay()->toDateString());
    }

    // ----- Prediksi & rekomendasi (US-20, US-21) -----

    private function prediksiPalsu(): array
    {
        $hari = fn (float $nilai) => array_map(fn (int $i) => [
            'tanggal' => today()->addDays($i)->toDateString(), 'nilai' => $i === 2 ? null : $nilai, 'tutup' => $i === 2,
        ], range(0, 6));

        return ['data' => [
            'modelAktif' => ['versi' => 'v3'],
            'prediksiDihitungPada' => '2026-12-12T23:06:00',
            'pengaturan' => ['faktorPengaman' => 0.5],
            'rekomendasiProduksi' => [
                ['produk' => ['id' => 11, 'nama' => 'Croissant Uji'], 'prediksi' => 57.6, 'prediksiBulat' => 58, 'simpanganGalat' => 7.2, 'faktorPengaman' => 0.5, 'pengaman' => 4, 'stokLayakJual' => 0, 'kebutuhan' => 62, 'jumlah' => 62, 'metode' => 'model'],
                ['produk' => ['id' => 12, 'nama' => 'Tartelette Uji'], 'prediksi' => 9.0, 'prediksiBulat' => 9, 'simpanganGalat' => 3.4, 'faktorPengaman' => 0.5, 'pengaman' => 2, 'stokLayakJual' => 0, 'kebutuhan' => 11, 'jumlah' => 11, 'metode' => 'seasonal_naive'],
            ],
            'daftarPrediksi' => [
                ['produk' => ['id' => 13, 'nama' => 'Produk tanpa riwayat'], 'metode' => 'rata_rata_7', 'total' => 0, 'hari' => $hari(0)],
                ['produk' => ['id' => 11, 'nama' => 'Croissant Uji'], 'metode' => 'model', 'total' => 345.6, 'hari' => $hari(57.6)],
            ],
            'prediksi' => [
                'produk' => ['nama' => 'Croissant Uji'], 'metode' => 'model', 'wape' => 0.2,
                'aktual' => [['tanggal' => today()->subDay()->toDateString(), 'unit' => 50]],
                'prediksi' => array_map(fn ($h) => [...$h, 'rekomendasi' => 62], $hari(57.6)),
            ],
        ]];
    }

    public function test_prediksi_menampilkan_rekomendasi_besok_dan_label_pembanding(): void
    {
        Http::fake([self::URL.'/internal/graphql' => Http::response($this->prediksiPalsu())]);

        $this->get('/admin/prediksi')->assertOk()
            ->assertSee('Model aktif v3 (LightGBM) · prediksi dihitung 12 Des 2026, 23.06 WIB')
            ->assertSee('Croissant Uji')
            ->assertSee('Produk tanpa riwayat')
            ->assertSee('Pembanding: seasonal naive')
            ->assertSee('Faktor pengaman k = 0,50')
            ->assertSee('Tutup')                                   // tab Prediksi 7 hari: hari tutup
            ->assertSee('Croissant Uji · 4 minggu aktual + 7 hari prediksi');

        Http::assertSent(fn (Request $r) => str_contains($r['query'], 'rekomendasiProduksi')
            && self::variabel($r)['tanggal'] === today()->addDay()->toDateString());
    }

    public function test_prediksi_bisa_beralih_ke_hari_ini(): void
    {
        Http::fake([self::URL.'/internal/graphql' => function (Request $r) {
            $data = $this->prediksiPalsu();
            $hariIni = (self::variabel($r)['tanggal'] ?? null) === today()->toDateString();
            $data['data']['rekomendasiProduksi'][0]['produk']['nama'] = $hariIni ? 'Roti hari ini' : 'Roti besok';

            return Http::response($data);
        }]);

        Livewire::test(PrediksiRekomendasi::class)
            ->assertSee('Roti besok')
            ->callAction(TestAction::make('hari-hari-ini')->schemaComponent(schema: 'content'))
            ->assertSet('hari', 'hari-ini')->assertSee('Roti hari ini')->assertDontSee('Roti besok')
            ->callAction(TestAction::make('hari-besok')->schemaComponent(schema: 'content'))
            ->assertSee('Roti besok')->assertDontSee('Roti hari ini');
    }

    // ----- Laporan (US-27) -----

    public function test_laporan_menampilkan_semua_tab_dan_peta_warna(): void
    {
        Http::fake([self::URL.'/internal/graphql' => Http::response(['data' => [
            'laporanPenjualan' => [
                'total' => ['omzet' => 2500000, 'unit' => 180, 'jumlahTransaksi' => 90, 'hariBuka' => 6],
                'perPeriode' => [['mulai' => '2026-11-16', 'sampai' => '2026-11-22', 'omzet' => 2500000, 'unit' => 180, 'jumlahTransaksi' => 90, 'hariBuka' => 6]],
                'perProduk' => [['produk' => ['id' => 1, 'nama' => 'Croissant Uji', 'kategori' => 'Pastri'], 'unit' => 100, 'omzet' => 1500000]],
            ],
            'penjualanPerJam' => [['hari' => 1, 'jam' => 7, 'rataRataUnit' => 4.0], ['hari' => 1, 'jam' => 8, 'rataRataUnit' => 12.5]],
            'laporanSisa' => ['totalUnit' => 14, 'totalNilai' => 210000,
                'perPeriode' => [['mulai' => '2026-11-16', 'sampai' => '2026-11-22', 'unit' => 14, 'nilai' => 210000]],
                'perProduk' => [['produk' => ['id' => 1, 'nama' => 'Croissant Uji'], 'unit' => 14, 'nilai' => 210000]]],
        ]])]);

        $this->get('/admin/laporan')->assertOk()
            ->assertSee('Rp2.500.000')
            ->assertSee('16 Nov – 22 Nov 2026')
            ->assertSee('60,0%')               // porsi omzet per produk
            ->assertSee('12,5')                // sel peta warna
            ->assertSee('Rata-rata unit terjual per jam')
            ->assertSee('Rp210.000');

        Http::assertSent(fn (Request $r) => self::variabel($r)['kelompok'] === 'minggu'
            && self::variabel($r)['sampai'] === today()->toDateString()
            && self::variabel($r)['mulai'] === today()->subDays(27)->toDateString());
    }

    public function test_laporan_menolak_rentang_lebih_dari_setahun(): void
    {
        Http::fake([self::URL.'/*' => Http::response(['data' => null], 503)]);

        Livewire::test(Laporan::class)
            ->assertSee('Laporan tidak dapat dimuat dari API')
            ->set('filter.mulai', '2025-01-01')
            ->set('filter.sampai', '2026-12-14')
            ->assertSee('Rentang laporan paling panjang satu tahun');
        Http::assertSentCount(1); // hanya saat halaman dibuka; rentang terlalu panjang tidak dikirim
    }

    // ----- Produksi: isi dari rekomendasi (US-15 KP 2) -----

    public function test_produksi_diisi_dari_rekomendasi_hari_ini(): void
    {
        $kembalikan = Repeater::fake();
        $a = $this->buatProduk(['nama' => 'Croissant Uji']);
        $b = $this->buatProduk(['nama' => 'Cookie Uji']);
        $c = $this->buatProduk(['nama' => 'Baguette Uji']);
        Http::fake([self::URL.'/internal/rekomendasi*' => Http::response([
            ['produk_id' => $a->id, 'nama' => 'Croissant Uji', 'jumlah' => 62],
            ['produk_id' => $c->id, 'nama' => 'Baguette Uji', 'jumlah' => 55],
            ['produk_id' => $b->id, 'nama' => 'Cookie Uji', 'jumlah' => 0],   // stok layak cukup
        ])]);

        Livewire::test(Produksi::class)
            ->assertSee('62')
            ->call('isiDariRekomendasi')
            ->assertNotified('Form diisi dari rekomendasi')
            ->assertSchemaStateSet(['baris' => [
                ['produk_id' => $a->id, 'jumlah' => 62],
                ['produk_id' => $c->id, 'jumlah' => 55],
            ]], 'form');

        Http::assertSent(fn (Request $r) => $r['tanggal'] === today()->toDateString()
            && $r->hasHeader('X-Internal-Token', 'token-internal-uji'));
        $kembalikan();
    }

    public function test_produksi_tetap_bisa_diisi_manual_saat_api_mati(): void
    {
        Livewire::test(Produksi::class)
            ->call('isiDariRekomendasi')
            ->assertNotified('Rekomendasi tidak dapat dimuat');
    }
}
