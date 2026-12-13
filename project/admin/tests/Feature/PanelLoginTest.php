<?php

namespace Tests\Feature;

use App\Models\Admin;
use Filament\Auth\Pages\Login;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use Livewire\Livewire;
use Tests\TestCase;

/** US-03: login panel memakai tabel admins. */
class PanelLoginTest extends TestCase
{
    use DatabaseTransactions;

    public function test_beranda_dialihkan_ke_panel(): void
    {
        $this->get('/')->assertRedirect('/admin');
    }

    public function test_tamu_dialihkan_ke_login(): void
    {
        $this->get('/admin')->assertRedirect('/admin/login');
    }

    public function test_admin_bisa_login(): void
    {
        $admin = Admin::create([
            'name' => 'Uji',
            'email' => 'uji-login@pos.test',
            'password' => 'Rahasia123',
        ]);

        Livewire::test(Login::class)
            ->fillForm(['email' => 'uji-login@pos.test', 'password' => 'Rahasia123'])
            ->call('authenticate')
            ->assertHasNoFormErrors()
            ->assertRedirect('/admin');

        $this->assertAuthenticatedAs($admin);
    }

    public function test_password_salah_ditolak(): void
    {
        Admin::create(['name' => 'Uji', 'email' => 'uji-login@pos.test', 'password' => 'Rahasia123']);

        Livewire::test(Login::class)
            ->fillForm(['email' => 'uji-login@pos.test', 'password' => 'salah'])
            ->call('authenticate')
            ->assertHasFormErrors(['email']);

        $this->assertGuest();
    }

    public function test_admin_pertama_dibuat_dari_seeder(): void
    {
        $this->seed();

        $this->assertDatabaseHas('admins', ['email' => env('ADMIN_EMAIL', 'admin@pos.test')]);
    }
}
