<?php

namespace App\Filament\Widgets;

use App\Services\DataDashboard;
use App\Support\Angka;
use Filament\Support\RawJs;
use Filament\Widgets\ChartWidget;

/** Grafik omzet 30 hari terakhir (US-26 KP 2). */
class GrafikOmzet extends ChartWidget
{
    protected static ?bool $isLazyLoaded = false;

    protected static bool $isDiscovered = false;

    protected ?string $heading = 'Omzet 30 hari terakhir';

    protected ?string $maxHeight = '260px';

    protected int|string|array $columnSpan = ['md' => 2];

    protected function getType(): string
    {
        return 'line';
    }

    protected function getData(): array
    {
        $titik = app(DataDashboard::class)->data()['omzetHarian'] ?? [];

        return [
            'datasets' => [[
                'label' => 'Omzet',
                'data' => array_column($titik, 'omzet'),
                'tension' => 0.25,
                'pointRadius' => 2,
            ]],
            'labels' => array_map(fn (array $t) => Angka::tanggal($t['tanggal'], 'j M'), $titik),
        ];
    }

    protected function getOptions(): RawJs
    {
        return RawJs::make(<<<'JS'
            {
                plugins: {
                    legend: { display: false },
                    tooltip: { callbacks: { label: (c) => 'Rp' + c.parsed.y.toLocaleString('id-ID') } },
                },
                scales: {
                    y: { beginAtZero: true, ticks: { callback: (v) => v === 0 ? 'Rp0' : v >= 1000000 ? 'Rp' + (v / 1000000).toLocaleString('id-ID') + ' jt' : 'Rp' + (v / 1000).toLocaleString('id-ID') + ' rb' } },
                },
            }
        JS);
    }
}
