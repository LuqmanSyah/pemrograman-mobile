<?php

namespace Tests\Feature;

use App\Enums\Peran;
use App\Filament\Resources\Penggunas\Pages\ManagePenggunas;
use App\Models\Admin;
use App\Models\Pengguna;
use Filament\Actions\CreateAction;
use Filament\Actions\DeleteAction;
use Filament\Actions\EditAction;
use Filament\Actions\Testing\TestAction;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Illuminate\Support\Facades\DB;
use Livewire\Livewire;
use Tests\TestCase;

/** US-02: admin mengelola akun aplikasi kasir dan pemilik. */
class PenggunaResourceTest extends TestCase
{
    use DatabaseTransactions;

    protected function setUp(): void
    {
        parent::setUp();

        $this->actingAs(Admin::create([
            'name' => 'Admin Uji',
            'email' => 'admin-uji@pos.test',
            'password' => 'Rahasia123',
        ]));
    }

    private function buatPengguna(array $data = []): Pengguna
    {
        return Pengguna::create([
            'nama' => 'Rina',
            'email' => 'rina-uji@roti.test',
            'peran' => Peran::Kasir,
            'aktif' => true,
            'password' => 'Kasir12345',
            ...$data,
        ]);
    }

    public function test_halaman_bisa_dibuka(): void
    {
        $this->get('/admin/pengguna')->assertOk()->assertSee('Pengguna aplikasi');
    }

    public function test_membuat_akun_dengan_hash_argon2id(): void
    {
        Livewire::test(ManagePenggunas::class)
            ->callAction(CreateAction::class, data: [
                'nama' => 'Dedi',
                'email' => 'Dedi-Uji@Roti.TEST',
                'peran' => 'kasir',
                'password' => 'Kasir12345',
                'aktif' => true,
            ])
            ->assertHasNoFormErrors();

        // Email disimpan huruf kecil karena FastAPI mencocokkan huruf kecil.
        $akun = Pengguna::where('email', 'dedi-uji@roti.test')->firstOrFail();
        $this->assertSame(Peran::Kasir, $akun->peran);
        $this->assertStringStartsWith('$argon2id$', $akun->password_hash);
        $this->assertTrue(password_verify('Kasir12345', $akun->password_hash));
    }

    public function test_email_harus_unik_tanpa_membedakan_huruf_besar(): void
    {
        $this->buatPengguna();

        Livewire::test(ManagePenggunas::class)
            ->callAction(CreateAction::class, data: [
                'nama' => 'Rina Lain',
                'email' => 'RINA-UJI@roti.test',
                'peran' => 'kasir',
                'password' => 'Kasir12345',
            ])
            ->assertHasFormErrors(['email' => 'unique']);
    }

    public function test_password_lemah_ditolak(): void
    {
        Livewire::test(ManagePenggunas::class)
            ->callAction(CreateAction::class, data: [
                'nama' => 'Dedi',
                'email' => 'dedi-uji@roti.test',
                'peran' => 'kasir',
                'password' => 'pendek',
            ])
            ->assertHasFormErrors(['password']);
    }

    public function test_peran_sistem_tidak_bisa_dipilih(): void
    {
        Livewire::test(ManagePenggunas::class)
            ->callAction(CreateAction::class, data: [
                'nama' => 'Palsu',
                'email' => 'palsu-uji@roti.test',
                'peran' => 'sistem',
                'password' => 'Kasir12345',
            ])
            ->assertHasFormErrors(['peran']);
    }

    public function test_tab_kasir_hanya_menampilkan_kasir(): void
    {
        $kasir = $this->buatPengguna();
        $pemilik = $this->buatPengguna([
            'nama' => 'Sari', 'email' => 'sari-uji@roti.test', 'peran' => Peran::Pemilik,
        ]);

        Livewire::test(ManagePenggunas::class)
            ->set('activeTab', 'kasir')
            ->assertCanSeeTableRecords([$kasir])
            ->assertCanNotSeeTableRecords([$pemilik]);
    }

    public function test_atur_ulang_password(): void
    {
        $akun = $this->buatPengguna();
        $hashLama = $akun->password_hash;

        Livewire::test(ManagePenggunas::class)
            ->callAction(TestAction::make('aturUlangPassword')->table($akun), data: [
                'password' => 'BaruSekali99',
            ])
            ->assertHasNoFormErrors();

        $akun->refresh();
        $this->assertNotSame($hashLama, $akun->password_hash);
        $this->assertTrue(password_verify('BaruSekali99', $akun->password_hash));
    }

    public function test_menonaktifkan_dan_mengaktifkan_akun(): void
    {
        $akun = $this->buatPengguna();

        Livewire::test(ManagePenggunas::class)
            ->assertActionHidden(TestAction::make('aktifkan')->table($akun))
            ->callAction(TestAction::make('nonaktifkan')->table($akun));
        $this->assertFalse($akun->refresh()->aktif);

        Livewire::test(ManagePenggunas::class)
            ->callAction(TestAction::make('aktifkan')->table($akun));
        $this->assertTrue($akun->refresh()->aktif);
    }

    public function test_akun_tanpa_transaksi_bisa_dihapus(): void
    {
        $akun = $this->buatPengguna();

        Livewire::test(ManagePenggunas::class)
            ->callAction(TestAction::make(DeleteAction::class)->table($akun));

        $this->assertModelMissing($akun);
    }

    public function test_akun_dengan_transaksi_tidak_bisa_dihapus(): void
    {
        $akun = $this->buatPengguna();
        DB::table('transaksi')->insert([
            'nomor' => 'UJI-0001',
            'kasir_id' => $akun->id,
            'waktu' => now(),
            'total' => 15000,
            'metode' => 'tunai',
            'status' => 'lunas',
            'uang_diterima' => 20000,
        ]);

        Livewire::test(ManagePenggunas::class)
            ->assertActionHidden(TestAction::make(DeleteAction::class)->table($akun))
            ->assertActionVisible(TestAction::make('nonaktifkan')->table($akun));
    }

    public function test_akun_sistem_tidak_bisa_diubah(): void
    {
        $sistem = $this->buatPengguna([
            'nama' => 'Data Historis', 'email' => 'sistem-uji@roti.test',
            'peran' => Peran::Sistem, 'aktif' => false,
        ]);

        Livewire::test(ManagePenggunas::class)
            ->assertCanSeeTableRecords([$sistem])
            ->assertActionHidden(TestAction::make(EditAction::class)->table($sistem))
            ->assertActionHidden(TestAction::make('aturUlangPassword')->table($sistem))
            ->assertActionHidden(TestAction::make('aktifkan')->table($sistem));
    }
}
