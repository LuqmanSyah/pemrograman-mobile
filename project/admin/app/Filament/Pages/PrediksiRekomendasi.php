<?php

namespace App\Filament\Pages;

use App\Enums\MetodePrediksi;
use App\Filament\Widgets\GrafikPrediksiProduk;
use App\Services\ApiTidakTersedia;
use App\Services\KlienApi;
use App\Support\Angka;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Pages\Page;
use Filament\Schemas\Components\Actions;
use Filament\Schemas\Components\Callout;
use Filament\Schemas\Components\Flex;
use Filament\Schemas\Components\Livewire;
use Filament\Schemas\Components\Section;
use Filament\Schemas\Components\Tabs;
use Filament\Schemas\Components\Tabs\Tab;
use Filament\Schemas\Components\Text;
use Filament\Schemas\Components\View;
use Filament\Schemas\Schema;
use Filament\Support\Icons\Heroicon;
use Illuminate\Support\Carbon;
use Illuminate\Support\HtmlString;
use Livewire\Attributes\Url;
use UnitEnum;

/**
 * Prediksi & rekomendasi (US-20, US-21, wireframe W16).
 *
 * Tab Rekomendasi produksi untuk hari ini atau besok, tab Prediksi 7 hari,
 * dan grafik produk yang dipilih. Semua angka dari /internal/graphql, yaitu
 * resolver yang sama dengan layar P02/P03 di aplikasi.
 */
class PrediksiRekomendasi extends Page
{
    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedPresentationChartLine;

    protected static string|UnitEnum|null $navigationGroup = 'Prediksi';

    protected static ?int $navigationSort = 1;

    protected static ?string $title = 'Prediksi & rekomendasi';

    protected static ?string $slug = 'prediksi';

    /** 'besok' (bawaan, untuk rencana produksi) atau 'hari-ini'. */
    #[Url]
    public string $hari = 'besok';

    #[Url(as: 'produk')]
    public ?int $produkId = null;

    /** @var array<string, mixed>|null */
    private ?array $data = null;

    private ?string $galat = null;

    public const QUERY = <<<'GRAPHQL'
        query PrediksiPanel($tanggal: Date!) {
          modelAktif { versi }
          prediksiDihitungPada
          pengaturan { faktorPengaman }
          rekomendasiProduksi(tanggal: $tanggal) {
            produk { id nama } prediksi prediksiBulat simpanganGalat faktorPengaman
            pengaman stokLayakJual kebutuhan jumlah metode
          }
          daftarPrediksi { produk { id nama } metode total hari { tanggal nilai tutup } }
        }
        GRAPHQL;

    private function tanggal(): Carbon
    {
        return $this->hari === 'hari-ini' ? today() : today()->addDay();
    }

    private function data(): ?array
    {
        if ($this->data === null && $this->galat === null) {
            try {
                $this->data = app(KlienApi::class)->graphql(self::QUERY, ['tanggal' => $this->tanggal()->toDateString()]);
            } catch (ApiTidakTersedia $e) {
                report($e);
                $this->galat = 'Data prediksi tidak dapat dimuat dari API. Coba muat ulang halaman.';
            }
        }

        return $this->data;
    }

    public function mount(): void
    {
        $this->produkId ??= $this->data()['rekomendasiProduksi'][0]['produk']['id'] ?? null;
    }

    public function getSubheading(): string
    {
        $d = $this->data();
        $model = $d['modelAktif'] ?? null;
        $teks = $model ? "Model aktif {$model['versi']} (LightGBM)" : 'Belum ada model aktif: semua produk memakai pembanding';
        if (! empty($d['prediksiDihitungPada'])) {
            $teks .= ' · prediksi dihitung '.Angka::tanggal($d['prediksiDihitungPada'], 'j M Y, H.i').' WIB';
        }

        return $teks;
    }

    public function pilihHari(string $hari): void
    {
        $this->hari = $hari === 'hari-ini' ? 'hari-ini' : 'besok';
        $this->data = null;
        // Filament membangun skema saat mencari tombol aksi, sebelum
        // pilihHari dipanggil. Render ulang dengan tanggal yang baru.
        $this->cacheSchema('content', null);
    }

    public function pilihProduk(int $id): void
    {
        $this->produkId = $id;
    }

    public function content(Schema $schema): Schema
    {
        $d = $this->data();
        if ($d === null) {
            return $schema->components([Callout::make($this->galat)->danger()]);
        }

        return $schema->components([
            Tabs::make()->persistTabInQueryString('tab')->tabs([
                Tab::make('Rekomendasi produksi')->schema([
                    Flex::make([
                        Actions::make([
                            $this->tombolHari('hari-ini', 'Hari ini, '.today()->translatedFormat('D j M')),
                            $this->tombolHari('besok', 'Besok, '.today()->addDay()->translatedFormat('D j M')),
                        ]),
                        Text::make('Faktor pengaman k = '.Angka::desimal($d['pengaturan']['faktorPengaman'], 2).' (ubah di Pengaturan)')
                            ->color('gray')->grow(false),
                    ])->verticallyAlignCenter(),
                    $this->tabelRekomendasi($d['rekomendasiProduksi']),
                ]),
                Tab::make('Prediksi 7 hari')->schema([$this->tabelPrediksi($d['daftarPrediksi'])]),
            ]),
            Section::make()->schema([
                Livewire::make(GrafikPrediksiProduk::class, ['produkId' => $this->produkId])
                    ->key('grafik-'.($this->produkId ?? 0)),
            ])->visible($this->produkId !== null),
        ]);
    }

    private function tombolHari(string $hari, string $label): Action
    {
        return Action::make('hari-'.$hari)
            ->label($label)
            ->color($this->hari === $hari ? 'primary' : 'gray')
            ->outlined($this->hari !== $hari)
            ->action(fn () => $this->pilihHari($hari));
    }

    private function labelMetode(string $metode): string|HtmlString
    {
        $m = MetodePrediksi::from($metode);

        return $m === MetodePrediksi::Model ? 'LightGBM' : new HtmlString('<span class="pos-label">'.e($m->labelPrediksi()).'</span>');
    }

    private function tabelRekomendasi(array $rekomendasi): View
    {
        $tanggal = $this->tanggal()->translatedFormat('l, j M Y');
        $baris = array_map(fn (array $r): array => [
            'dipilih' => $r['produk']['id'] === $this->produkId,
            'klik' => "pilihProduk({$r['produk']['id']})",
            'sel' => [
                $r['produk']['nama'],
                $this->labelMetode($r['metode']),
                Angka::bulat($r['prediksiBulat']),
                Angka::desimal($r['simpanganGalat']),
                '+'.Angka::bulat($r['pengaman']),
                Angka::bulat($r['stokLayakJual']),
                new HtmlString('<strong>'.Angka::bulat($r['jumlah']).'</strong>'),
            ],
        ], $rekomendasi);

        return View::make('pos.tabel')->viewData([
            'kolom' => [
                ['label' => 'Produk'], ['label' => 'Metode'], ['label' => 'Prediksi', 'kanan' => true],
                ['label' => 'σ galat', 'kanan' => true], ['label' => 'Pengaman k·σ', 'kanan' => true],
                ['label' => 'Stok layak', 'kanan' => true], ['label' => 'Rekomendasi', 'kanan' => true],
            ],
            'baris' => $baris,
            'kosong' => "Belum ada prediksi untuk {$tanggal}, atau hari itu toko tutup.",
        ]);
    }

    private function tabelPrediksi(array $daftar): View
    {
        $tanggal = array_column($daftar[0]['hari'] ?? [], 'tanggal');
        $baris = array_map(fn (array $p): array => [
            'dipilih' => $p['produk']['id'] === $this->produkId,
            'klik' => "pilihProduk({$p['produk']['id']})",
            'sel' => [
                $p['produk']['nama'],
                $this->labelMetode($p['metode']),
                ...array_map(fn (array $h) => $h['tutup'] ? 'Tutup' : Angka::desimal($h['nilai']), $p['hari']),
                new HtmlString('<strong>'.Angka::desimal($p['total']).'</strong>'),
            ],
        ], $daftar);

        return View::make('pos.tabel')->viewData([
            'kolom' => [
                ['label' => 'Produk'], ['label' => 'Metode'],
                ...array_map(fn (string $t) => ['label' => Angka::tanggal($t, 'D j/n'), 'kanan' => true], $tanggal),
                ['label' => 'Total', 'kanan' => true],
            ],
            'baris' => $baris,
            'kosong' => 'Belum ada prediksi. Jalankan pelatihan di halaman Model.',
        ]);
    }
}
