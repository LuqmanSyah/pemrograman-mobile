<?php

namespace Tests\Feature;

use App\Filament\Resources\Produks\Pages\CreateProduk;
use App\Filament\Resources\Produks\Pages\EditProduk;
use App\Filament\Resources\Produks\Pages\ListProduks;
use App\Models\Produk;
use Filament\Actions\DeleteAction;
use Filament\Actions\Testing\TestAction;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\Storage;
use Livewire\Livewire;
use Tests\Concerns\MembuatDataUji;
use Tests\TestCase;

/** US-05: admin mengelola produk; UAT-02 bagian panel. */
class ProdukResourceTest extends TestCase
{
    use DatabaseTransactions;
    use MembuatDataUji;

    // PNG 4x4 dan 4x2 piksel (container panel tidak punya GD untuk membuat gambar palsu).
    private const PNG_PERSEGI = 'iVBORw0KGgoAAAANSUhEUgAAAAQAAAAECAIAAAAmkwkpAAAAEElEQVR4nGM45MgDRwzEcQDEAxDxkT0TmwAAAABJRU5ErkJggg==';

    private const PNG_MELEBAR = 'iVBORw0KGgoAAAANSUhEUgAAAAQAAAACCAIAAADwyuo0AAAAEElEQVR4nGM45MgDRwzIHABz4gh5qwo6lAAAAABJRU5ErkJggg==';

    protected function setUp(): void
    {
        parent::setUp();
        $this->masukSebagaiAdmin();
        Storage::fake('public');
    }

    private function dataProduk(array $data = []): array
    {
        return [
            'nama' => 'Croissant Uji',
            'kategori_id' => $this->buatKategori()->id,
            'harga' => '15000',
            'umur_simpan_hari' => 1,
            'aktif' => true,
            ...$data,
        ];
    }

    private function png(string $base64, string $nama = 'roti.png'): UploadedFile
    {
        return UploadedFile::fake()->createWithContent($nama, base64_decode($base64));
    }

    public function test_halaman_daftar_dan_form_bisa_dibuka(): void
    {
        $produk = $this->buatProduk();

        $this->get('/admin/produk')->assertOk()->assertSee('Buat produk');
        $this->get('/admin/produk/buat')->assertOk();
        $this->get("/admin/produk/{$produk->id}/ubah")->assertOk()->assertSee('Ringkasan')->assertSee('Kartu stok produk ini');
    }

    public function test_membuat_produk_dengan_stok_awal_nol(): void
    {
        Livewire::test(CreateProduk::class)
            ->fillForm($this->dataProduk())
            ->call('create')
            ->assertHasNoFormErrors();

        $produk = Produk::where('nama', 'Croissant Uji')->sole();
        $this->assertSame(15000, $produk->harga);
        $this->assertSame(0, $produk->stok);
        $this->assertNull($produk->foto);
    }

    public function test_stok_tidak_bisa_diisi_lewat_atribut_massal(): void
    {
        $produk = Produk::create([...$this->dataProduk(), 'stok' => 99]);

        $this->assertSame(0, $produk->fresh()->stok);
    }

    public function test_validasi_nama_unik_harga_dan_umur_simpan(): void
    {
        $this->buatProduk(['nama' => 'Croissant Uji']);

        Livewire::test(CreateProduk::class)
            ->fillForm($this->dataProduk(['harga' => '0', 'umur_simpan_hari' => 0]))
            ->call('create')
            ->assertHasFormErrors(['nama' => 'unique', 'harga' => 'min', 'umur_simpan_hari' => 'min']);
    }

    public function test_harga_dengan_pemisah_ribuan_disimpan_sebagai_bilangan_bulat(): void
    {
        Livewire::test(CreateProduk::class)
            ->fillForm($this->dataProduk(['harga' => '22.500']))
            ->call('create')
            ->assertHasNoFormErrors();

        $this->assertSame(22500, Produk::where('nama', 'Croissant Uji')->value('harga'));
    }

    public function test_mengubah_harga_dan_menonaktifkan_produk(): void
    {
        $produk = $this->buatProduk(['harga' => 15000]);

        Livewire::test(EditProduk::class, ['record' => $produk->id])
            ->fillForm(['harga' => '16000', 'aktif' => false])
            ->call('save')
            ->assertHasNoFormErrors();

        $produk->refresh();
        $this->assertSame(16000, $produk->harga);
        $this->assertFalse($produk->aktif);
    }

    public function test_foto_persegi_disimpan_di_disk_public_dengan_path_relatif(): void
    {
        Livewire::test(CreateProduk::class)
            ->fillForm($this->dataProduk(['foto' => $this->png(self::PNG_PERSEGI)]))
            ->call('create')
            ->assertHasNoFormErrors();

        $foto = Produk::where('nama', 'Croissant Uji')->value('foto');
        $this->assertMatchesRegularExpression('#^produk/[^/]+\.png$#', $foto);
        Storage::disk('public')->assertExists($foto);
    }

    public function test_foto_yang_tidak_persegi_ditolak(): void
    {
        Livewire::test(CreateProduk::class)
            ->fillForm($this->dataProduk(['foto' => $this->png(self::PNG_MELEBAR)]))
            ->call('create')
            ->assertHasFormErrors(['foto']);
    }

    public function test_foto_lebih_dari_2_mb_ditolak(): void
    {
        $besar = UploadedFile::fake()->create('besar.jpg', 2049, 'image/jpeg');

        Livewire::test(CreateProduk::class)
            ->fillForm($this->dataProduk(['foto' => $besar]))
            ->call('create')
            ->assertHasFormErrors(['foto']);
    }

    public function test_berkas_selain_gambar_ditolak(): void
    {
        $pdf = UploadedFile::fake()->create('menu.pdf', 10, 'application/pdf');

        Livewire::test(CreateProduk::class)
            ->fillForm($this->dataProduk(['foto' => $pdf]))
            ->call('create')
            ->assertHasFormErrors(['foto']);
    }

    public function test_foto_lama_dihapus_saat_diganti(): void
    {
        Storage::disk('public')->put('produk/lama.png', base64_decode(self::PNG_PERSEGI));
        $produk = $this->buatProduk(['foto' => 'produk/lama.png']);

        $produk->update(['foto' => 'produk/baru.png']);

        Storage::disk('public')->assertMissing('produk/lama.png');
    }

    public function test_tab_nonaktif_hanya_menampilkan_produk_nonaktif(): void
    {
        $aktif = $this->buatProduk();
        $nonaktif = $this->buatProduk(['aktif' => false]);

        Livewire::test(ListProduks::class)
            ->set('activeTab', 'nonaktif')
            ->searchTable('Produk Uji')
            ->assertCanSeeTableRecords([$nonaktif])
            ->assertCanNotSeeTableRecords([$aktif]);
    }

    public function test_aksi_massal_ubah_kategori(): void
    {
        $a = $this->buatProduk();
        $b = $this->buatProduk();
        $tujuan = $this->buatKategori(['nama' => 'Pastri Uji']);

        Livewire::test(ListProduks::class)
            ->selectTableRecords([$a->id, $b->id])
            ->callAction(TestAction::make('ubahKategori')->table()->bulk(), data: ['kategori_id' => $tujuan->id])
            ->assertHasNoFormErrors();

        $this->assertSame($tujuan->id, $a->refresh()->kategori_id);
        $this->assertSame($tujuan->id, $b->refresh()->kategori_id);
    }

    public function test_produk_tanpa_riwayat_bisa_dihapus(): void
    {
        $produk = $this->buatProduk();

        Livewire::test(EditProduk::class, ['record' => $produk->id])
            ->callAction(DeleteAction::class);

        $this->assertModelMissing($produk);
    }

    public function test_produk_yang_punya_kartu_stok_atau_pernah_terjual_tidak_bisa_dihapus(): void
    {
        $diproduksi = $this->buatProduk(stok: 5);
        $terjual = $this->buatProduk(stok: 5);
        $this->jualTunai($terjual, 1);

        foreach ([$diproduksi, $terjual] as $produk) {
            $this->assertFalse($produk->bisaDihapus());
            Livewire::test(EditProduk::class, ['record' => $produk->id])
                ->assertActionHidden(DeleteAction::class);
        }
    }
}
