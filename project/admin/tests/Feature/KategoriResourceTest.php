<?php

namespace Tests\Feature;

use App\Filament\Resources\Kategoris\Pages\ManageKategoris;
use App\Models\Kategori;
use Filament\Actions\CreateAction;
use Filament\Actions\DeleteAction;
use Filament\Actions\EditAction;
use Filament\Actions\Testing\TestAction;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Livewire\Livewire;
use Tests\Concerns\MembuatDataUji;
use Tests\TestCase;

/** US-04: admin mengelola kategori produk. */
class KategoriResourceTest extends TestCase
{
    use DatabaseTransactions;
    use MembuatDataUji;

    protected function setUp(): void
    {
        parent::setUp();
        $this->masukSebagaiAdmin();
    }

    public function test_halaman_bisa_dibuka(): void
    {
        $this->get('/admin/kategori')->assertOk()->assertSee('Kategori')->assertSee('Ubah urutan');
    }

    public function test_membuat_kategori_di_urutan_terakhir_sebelum_belum_dikategorikan(): void
    {
        $this->buatKategori(['nama' => 'Roti Uji', 'urutan' => 500]);

        Livewire::test(ManageKategoris::class)
            ->callAction(CreateAction::class, data: ['nama' => 'Minuman Uji', 'aktif' => true])
            ->assertHasNoFormErrors();

        $baru = Kategori::where('nama', 'Minuman Uji')->sole();
        $this->assertSame(501, $baru->urutan);
        $this->assertTrue($baru->aktif);
    }

    public function test_nama_kategori_harus_unik(): void
    {
        $this->buatKategori(['nama' => 'Roti Uji']);

        Livewire::test(ManageKategoris::class)
            ->callAction(CreateAction::class, data: ['nama' => 'Roti Uji'])
            ->assertHasFormErrors(['nama' => 'unique']);
    }

    public function test_mengubah_nama_kategori(): void
    {
        $kategori = $this->buatKategori(['nama' => 'Roti Uji']);

        Livewire::test(ManageKategoris::class)
            ->callAction(TestAction::make(EditAction::class)->table($kategori), data: ['nama' => 'Roti Tawar Uji'])
            ->assertHasNoFormErrors();

        $this->assertSame('Roti Tawar Uji', $kategori->refresh()->nama);
    }

    public function test_mengatur_urutan_dengan_menyeret(): void
    {
        $a = $this->buatKategori(['urutan' => 1]);
        $b = $this->buatKategori(['urutan' => 2]);
        $semua = Kategori::orderBy('urutan')->pluck('id')->map(fn ($id) => (string) $id)->all();
        // Pindahkan $b ke paling atas.
        $urutanBaru = [(string) $b->id, ...array_values(array_diff($semua, [(string) $b->id]))];

        Livewire::test(ManageKategoris::class)->call('reorderTable', $urutanBaru);

        $this->assertLessThan($a->refresh()->urutan, $b->refresh()->urutan);
    }

    public function test_menonaktifkan_kategori_lewat_toggle(): void
    {
        $kategori = $this->buatKategori();

        Livewire::test(ManageKategoris::class)
            ->call('updateTableColumnState', 'aktif', (string) $kategori->id, false);

        $this->assertFalse($kategori->refresh()->aktif);
    }

    public function test_kategori_tanpa_produk_bisa_dihapus(): void
    {
        $kategori = $this->buatKategori();

        Livewire::test(ManageKategoris::class)
            ->callAction(TestAction::make(DeleteAction::class)->table($kategori));

        $this->assertModelMissing($kategori);
    }

    public function test_kategori_yang_dipakai_produk_tidak_bisa_dihapus(): void
    {
        $kategori = $this->buatKategori();
        $this->buatProduk(['kategori_id' => $kategori->id]);

        Livewire::test(ManageKategoris::class)
            ->assertCanSeeTableRecords([$kategori])
            ->assertActionHidden(TestAction::make(DeleteAction::class)->table($kategori))
            ->assertActionVisible(TestAction::make(EditAction::class)->table($kategori));
    }
}
