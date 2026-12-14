<?php

namespace App\Filament\Widgets;

use App\Services\DataDashboard;
use App\Support\Angka;
use Filament\Widgets\ChartWidget;

/** Porsi metode pembayaran hari ini: tunai dan Midtrans (US-26 KP 4). */
class MetodePembayaran extends ChartWidget
{
    protected static ?bool $isLazyLoaded = false;

    protected static bool $isDiscovered = false;

    protected ?string $heading = 'Metode pembayaran hari ini';

    protected ?string $maxHeight = '260px';

    protected int|string|array $columnSpan = 1;

    protected function getType(): string
    {
        return 'doughnut';
    }

    protected function getData(): array
    {
        $porsi = app(DataDashboard::class)->data()['metodePembayaran'] ?? [];
        $total = array_sum(array_column($porsi, 'jumlahTransaksi'));
        $nama = ['tunai' => 'Tunai', 'non_tunai' => 'Midtrans'];

        return [
            'datasets' => [[
                'data' => array_column($porsi, 'jumlahTransaksi'),
                'backgroundColor' => ['#d97706', '#d1d5db'],
                'borderWidth' => 0,
            ]],
            'labels' => array_map(function (array $p) use ($total, $nama): string {
                $persen = $total ? Angka::persen($p['jumlahTransaksi'] / $total, 0) : '0%';

                return "{$nama[$p['metode']]} {$persen} · {$p['jumlahTransaksi']} transaksi";
            }, $porsi),
        ];
    }

    protected function getOptions(): array
    {
        return [
            'cutout' => '65%',
            'plugins' => ['legend' => ['position' => 'bottom']],
            'scales' => ['x' => ['display' => false], 'y' => ['display' => false]],
        ];
    }
}
