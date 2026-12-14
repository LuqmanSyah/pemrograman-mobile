<?php

namespace App\Filament\Pages;

use App\Filament\Widgets\GrafikOmzet;
use App\Filament\Widgets\MetodePembayaran;
use App\Filament\Widgets\ProdukBerisikoHabis;
use App\Filament\Widgets\ProdukTerlaris;
use App\Filament\Widgets\StatistikHariIni;
use App\Services\DataDashboard;
use App\Support\Angka;
use Filament\Pages\Dashboard as DashboardDasar;

/**
 * Dashboard panel (US-26, wireframe W02). Angkanya diambil dari query
 * GraphQL `dashboard` yang sama dengan Dashboard aplikasi, lewat
 * /internal/graphql (UAT-14). Semua widget dirender dalam satu request
 * sehingga hanya ada satu query.
 */
class Dashboard extends DashboardDasar
{
    public function getSubheading(): string
    {
        $d = app(DataDashboard::class)->data();
        $tanggal = Angka::tanggal($d['tanggal'] ?? now(), 'l, j F Y');
        if (! empty($d['dataSampai'])) {
            return "{$tanggal} · data sampai ".Angka::tanggal($d['dataSampai'], 'H.i').' WIB';
        }

        return "{$tanggal} · belum ada transaksi hari ini";
    }

    public function getColumns(): int|array
    {
        return ['md' => 3];
    }

    public function getWidgets(): array
    {
        return [
            StatistikHariIni::class,
            GrafikOmzet::class,
            MetodePembayaran::class,
            ProdukTerlaris::class,
            ProdukBerisikoHabis::class,
        ];
    }
}
