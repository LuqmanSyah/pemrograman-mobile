<?php

namespace App\Filament\Widgets;

use App\Services\DataDashboard;
use App\Support\Angka;
use App\Support\Rupiah;
use Filament\Support\Icons\Heroicon;
use Filament\Widgets\StatsOverviewWidget;
use Filament\Widgets\StatsOverviewWidget\Stat;

/** Kartu statistik hari ini dibanding hari yang sama minggu lalu (US-26 KP 1). */
class StatistikHariIni extends StatsOverviewWidget
{
    protected static ?bool $isLazyLoaded = false;

    protected static bool $isDiscovered = false;

    protected ?string $pollingInterval = null;

    protected int|string|array $columnSpan = 'full';

    protected function getStats(): array
    {
        $dashboard = app(DataDashboard::class);
        $d = $dashboard->data();
        if ($d === null) {
            return [Stat::make('Dashboard', '–')->description($dashboard->galat())->color('danger')];
        }
        $p = $d['pembanding'];
        $label = 'dibanding '.Angka::tanggal($p['tanggal'], 'D, j M');

        return [
            $this->persen(Stat::make('Omzet hari ini', Rupiah::format($d['omzet'])), $d['omzet'], $p['omzet'], $label),
            $this->selisih(Stat::make('Jumlah transaksi', Angka::bulat($d['jumlahTransaksi'])), $d['jumlahTransaksi'], $p['jumlahTransaksi'], $label),
            $this->persen(Stat::make('Rata-rata nilai transaksi', Rupiah::format($d['rataRataTransaksi'])), $d['rataRataTransaksi'], $p['rataRataTransaksi'], $label),
        ];
    }

    /** "naik 8% dibanding Min, 6 Des"; tanpa persen bila minggu lalu nol. */
    private function persen(Stat $stat, int $kini, int $lalu, string $label): Stat
    {
        if ($lalu === 0) {
            return $stat->description($kini === 0 ? "sama {$label}" : "minggu lalu belum ada penjualan")->color('gray');
        }
        $ubah = ($kini - $lalu) / $lalu;

        return $this->arah($stat, $ubah, Angka::persen(abs($ubah), 0)." {$label}");
    }

    /** "turun 3 dibanding Min, 6 Des". */
    private function selisih(Stat $stat, int $kini, int $lalu, string $label): Stat
    {
        return $this->arah($stat, $kini - $lalu, Angka::bulat(abs($kini - $lalu))." {$label}");
    }

    private function arah(Stat $stat, float $ubah, string $teks): Stat
    {
        return match (true) {
            $ubah > 0 => $stat->description("naik {$teks}")->descriptionIcon(Heroicon::ArrowTrendingUp)->color('success'),
            $ubah < 0 => $stat->description("turun {$teks}")->descriptionIcon(Heroicon::ArrowTrendingDown)->color('danger'),
            default => $stat->description("sama {$teks}")->color('gray'),
        };
    }
}
