<?php

namespace App\Filament\Widgets;

use App\Services\ApiTidakTersedia;
use App\Services\KlienApi;
use App\Support\Angka;
use Filament\Support\RawJs;
use Filament\Widgets\ChartWidget;

/**
 * Grafik satu produk: penjualan aktual 4 minggu terakhir disambung prediksi
 * 7 hari (US-20 KP 2). Data dari query GraphQL `prediksi`, sama dengan
 * layar detail produk di aplikasi (P03).
 */
class GrafikPrediksiProduk extends ChartWidget
{
    protected static ?bool $isLazyLoaded = false;

    protected static bool $isDiscovered = false;

    protected ?string $maxHeight = '280px';

    protected int|string|array $columnSpan = 'full';

    public ?int $produkId = null;

    /** @var array<string, mixed>|null */
    private ?array $grafik = null;

    public const QUERY = <<<'GRAPHQL'
        query GrafikPrediksi($id: Int!) {
          prediksi(produkId: $id) {
            produk { nama }
            metode wape
            aktual { tanggal unit }
            prediksi { tanggal nilai rekomendasi tutup }
          }
        }
        GRAPHQL;

    private function grafik(): ?array
    {
        if ($this->grafik === null && $this->produkId) {
            try {
                $this->grafik = app(KlienApi::class)->graphql(self::QUERY, ['id' => $this->produkId])['prediksi'];
            } catch (ApiTidakTersedia $e) {
                report($e);
                $this->grafik = [];
            }
        }

        return $this->grafik ?: null;
    }

    public function getHeading(): ?string
    {
        $g = $this->grafik();

        return $g ? "{$g['produk']['nama']} · 4 minggu aktual + 7 hari prediksi" : 'Pilih produk untuk melihat grafik';
    }

    public function getDescription(): ?string
    {
        $g = $this->grafik();
        if (! $g || ! $g['metode']) {
            return null;
        }
        $metode = $g['metode'] === 'model' ? 'LightGBM' : 'pembanding '.str_replace('_', ' ', $g['metode']);

        return "Metode: {$metode} · WAPE produk pada periode uji ".Angka::persen($g['wape']).' · titik kosong = toko tutup';
    }

    protected function getType(): string
    {
        return 'line';
    }

    protected function getData(): array
    {
        $g = $this->grafik();
        if (! $g) {
            return ['datasets' => [], 'labels' => []];
        }
        $nAktual = count($g['aktual']);
        $labels = [
            ...array_map(fn (array $t) => Angka::tanggal($t['tanggal'], 'j M'), $g['aktual']),
            ...array_map(fn (array $t, int $i) => Angka::tanggal($t['tanggal'], 'j M').($i === 0 ? ' (hari ini)' : ''), $g['prediksi'], array_keys($g['prediksi'])),
        ];

        return [
            'labels' => $labels,
            'datasets' => [
                [
                    'label' => 'Aktual',
                    'data' => [...array_column($g['aktual'], 'unit'), ...array_fill(0, count($g['prediksi']), null)],
                    'borderColor' => '#78716c',
                    'backgroundColor' => '#78716c',
                    'pointRadius' => 2,
                    'spanGaps' => false,
                ],
                [
                    'label' => 'Prediksi',
                    'data' => [...array_fill(0, $nAktual, null), ...array_map(fn ($t) => $t['nilai'] === null ? null : round($t['nilai'], 1), $g['prediksi'])],
                    'borderColor' => '#d97706',
                    'backgroundColor' => '#d97706',
                    'borderDash' => [6, 4],
                    'pointRadius' => 3,
                    'spanGaps' => false,
                ],
            ],
        ];
    }

    protected function getOptions(): RawJs
    {
        return RawJs::make(<<<'JS'
            {
                plugins: { legend: { position: 'bottom' } },
                scales: { y: { beginAtZero: true, title: { display: true, text: 'unit' } } },
            }
        JS);
    }
}
