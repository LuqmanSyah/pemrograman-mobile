<?php

namespace App\Filament\Pages;

use App\Services\ApiTidakTersedia;
use App\Services\KlienApi;
use App\Support\Angka;
use App\Support\Rupiah;
use BackedEnum;
use Filament\Forms\Components\DatePicker;
use Filament\Forms\Components\Select;
use Filament\Pages\Page;
use Filament\Schemas\Components\Callout;
use Filament\Schemas\Components\EmbeddedSchema;
use Filament\Schemas\Components\Grid;
use Filament\Schemas\Components\Section;
use Filament\Schemas\Components\Tabs;
use Filament\Schemas\Components\Tabs\Tab;
use Filament\Schemas\Components\Utilities\Get;
use Filament\Schemas\Components\View;
use Filament\Schemas\Schema;
use Filament\Support\Icons\Heroicon;
use Illuminate\Support\Carbon;
use Illuminate\Support\HtmlString;
use UnitEnum;

/**
 * Laporan (US-27, wireframe W14-W15): penjualan per periode, per produk,
 * rata-rata per jam (peta warna), dan sisa. Hanya transaksi lunas yang
 * dihitung; angka dari /internal/graphql (layanan/ringkasan.py), sama dengan
 * angka dashboard. Ekspor CSV (US-29) dijadwalkan di M7.
 */
class Laporan extends Page
{
    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedChartBar;

    protected static string|UnitEnum|null $navigationGroup = 'Penjualan';

    protected static ?int $navigationSort = 2;

    protected static ?string $title = 'Laporan';

    protected static ?string $slug = 'laporan';

    public const KELOMPOK = ['hari' => 'Per hari', 'minggu' => 'Per minggu', 'bulan' => 'Per bulan'];

    public const HARI = [1 => 'Sen', 2 => 'Sel', 3 => 'Rab', 4 => 'Kam', 5 => 'Jum', 6 => 'Sab', 7 => 'Min'];

    /** @var array<string, mixed>|null */
    public ?array $filter = [];

    /** @var array<string, mixed>|null */
    private ?array $data = null;

    private ?string $galat = null;

    public const QUERY = <<<'GRAPHQL'
        query LaporanPanel($mulai: Date!, $sampai: Date!, $kelompok: Kelompok!) {
          laporanPenjualan(mulai: $mulai, sampai: $sampai, kelompok: $kelompok) {
            total { omzet unit jumlahTransaksi hariBuka }
            perPeriode { mulai sampai omzet unit jumlahTransaksi hariBuka }
            perProduk { produk { id nama kategori } unit omzet }
          }
          penjualanPerJam(mulai: $mulai, sampai: $sampai) { hari jam rataRataUnit }
          laporanSisa(mulai: $mulai, sampai: $sampai, kelompok: $kelompok) {
            totalUnit totalNilai
            perPeriode { mulai sampai unit nilai }
            perProduk { produk { id nama } unit nilai }
          }
        }
        GRAPHQL;

    public function mount(): void
    {
        $this->filterForm->fill([
            'mulai' => today()->subDays(27)->toDateString(),
            'sampai' => today()->toDateString(),
            'kelompok' => 'minggu',
        ]);
    }

    public function filterForm(Schema $schema): Schema
    {
        return $schema
            ->statePath('filter')
            ->columns(['md' => 4])
            ->components([
                DatePicker::make('mulai')->label('Dari')->required()->native(false)->displayFormat('j M Y')
                    ->maxDate(fn (Get $get) => $get('sampai'))->live()->afterStateUpdated(fn () => $this->muatUlang()),
                DatePicker::make('sampai')->label('Sampai')->required()->native(false)->displayFormat('j M Y')
                    ->minDate(fn (Get $get) => $get('mulai'))->live()->afterStateUpdated(fn () => $this->muatUlang()),
                Select::make('kelompok')->label('Kelompokkan')->options(self::KELOMPOK)->required()
                    ->selectablePlaceholder(false)->live()->afterStateUpdated(fn () => $this->muatUlang()),
            ]);
    }

    private function muatUlang(): void
    {
        $this->data = null;
        $this->cacheSchema('content', null);
    }

    private function data(): ?array
    {
        $f = $this->filter;
        if (blank($f['mulai'] ?? null) || blank($f['sampai'] ?? null)) {
            $this->galat = 'Pilih rentang tanggal.';

            return null;
        }
        $selisih = Carbon::parse($f['mulai'])->diffInDays(Carbon::parse($f['sampai']));
        if ($selisih < 0) {
            $this->galat = 'Tanggal akhir tidak boleh sebelum tanggal awal.';

            return null;
        }
        if ($selisih > 365) {
            $this->galat = 'Rentang laporan paling panjang satu tahun (366 hari).';

            return null;
        }
        if ($this->data === null) {
            try {
                $this->galat = null;
                $this->data = app(KlienApi::class)->graphql(self::QUERY, [
                    'mulai' => Carbon::parse($f['mulai'])->toDateString(),
                    'sampai' => Carbon::parse($f['sampai'])->toDateString(),
                    'kelompok' => $f['kelompok'] ?? 'minggu',
                ]);
            } catch (ApiTidakTersedia $e) {
                report($e);
                $this->galat = 'Laporan tidak dapat dimuat dari API. Coba lagi beberapa saat.';
            }
        }

        return $this->data;
    }

    public function content(Schema $schema): Schema
    {
        return $schema->components([EmbeddedSchema::make('filterForm'), ...$this->isi()]);
    }

    private function isi(): array
    {
        $d = $this->data();
        if ($d === null) {
            return [Callout::make($this->galat)->warning()];
        }
        $p = $d['laporanPenjualan'];
        $s = $d['laporanSisa'];

        return [
            Tabs::make()->persistTabInQueryString('tab')->tabs([
                Tab::make('Penjualan')->schema([
                    View::make('pos.kv')->viewData(['baris' => [
                        'Omzet' => Rupiah::format($p['total']['omzet']),
                        'Unit terjual' => Angka::bulat($p['total']['unit']),
                        'Transaksi' => Angka::bulat($p['total']['jumlahTransaksi']),
                        'Hari buka' => Angka::bulat($p['total']['hariBuka']),
                    ]])->extraAttributes(['style' => 'max-width: 24rem']),
                    $this->tabel(['Periode', ['Hari buka'], ['Transaksi'], ['Unit'], ['Omzet']], array_map(fn ($r) => [
                        $this->periode($r), Angka::bulat($r['hariBuka']), Angka::bulat($r['jumlahTransaksi']),
                        Angka::bulat($r['unit']), Rupiah::format($r['omzet']),
                    ], $p['perPeriode'])),
                ]),
                Tab::make('Per produk')->schema([
                    $this->tabel(['Produk', 'Kategori', ['Unit'], ['Omzet'], ['Porsi omzet']], array_map(fn ($r) => [
                        $r['produk']['nama'], $r['produk']['kategori'], Angka::bulat($r['unit']), Rupiah::format($r['omzet']),
                        $p['total']['omzet'] ? Angka::persen($r['omzet'] / $p['total']['omzet']) : '–',
                    ], $p['perProduk']), 'Tidak ada penjualan pada rentang ini.'),
                ]),
                Tab::make('Per jam')->schema([
                    Section::make('Rata-rata unit terjual per jam')
                        ->description('Rata-rata per hari buka untuk setiap hari dalam seminggu; baris tanpa penjualan sama sekali ditandai tutup.')
                        ->schema([View::make('pos.heatmap')->viewData($this->heatmap($d['penjualanPerJam']))]),
                ]),
                Tab::make('Sisa')->schema([
                    View::make('pos.kv')->viewData(['baris' => [
                        'Total sisa' => Angka::bulat($s['totalUnit']).' pcs',
                        'Nilai (harga jual saat ini)' => Rupiah::format($s['totalNilai']),
                    ]])->extraAttributes(['style' => 'max-width: 24rem']),
                    Grid::make(['lg' => 2])->schema([
                        $this->tabel(['Periode', ['Unit'], ['Nilai']], array_map(fn ($r) => [
                            $this->periode($r), Angka::bulat($r['unit']), Rupiah::format($r['nilai']),
                        ], $s['perPeriode'])),
                        $this->tabel(['Produk', ['Unit'], ['Nilai']], array_map(fn ($r) => [
                            $r['produk']['nama'], Angka::bulat($r['unit']), Rupiah::format($r['nilai']),
                        ], $s['perProduk']), 'Belum ada sisa yang dicatat pada rentang ini.'),
                    ]),
                ]),
            ]),
        ];
    }

    private function periode(array $r): string
    {
        if ($r['mulai'] === $r['sampai']) {
            return Angka::tanggal($r['mulai'], 'D, j M Y');
        }
        if (($this->filter['kelompok'] ?? '') === 'bulan') {
            return Angka::tanggal($r['mulai'], 'F Y').' ('.Angka::tanggal($r['mulai'], 'j').'–'.Angka::tanggal($r['sampai'], 'j M').')';
        }

        return Angka::tanggal($r['mulai'], 'j M').' – '.Angka::tanggal($r['sampai'], 'j M Y');
    }

    /** Sel peta warna: 6 tingkat warna amber menurut nilai relatif terhadap maksimum. */
    private function heatmap(array $sel): array
    {
        $jam = array_column($sel, 'jam');
        if ($jam === []) {
            return ['jam' => [], 'baris' => []];
        }
        $rentang = range(min($jam), max($jam));
        $maks = max(array_column($sel, 'rataRataUnit')) ?: 1;
        $nilai = [];
        foreach ($sel as $s) {
            $nilai[$s['hari']][$s['jam']] = $s['rataRataUnit'];
        }
        $warna = ['#fffbeb', '#fef3c7', '#fde68a', '#fbbf24', '#d97706', '#92400e'];
        $baris = [];
        foreach (self::HARI as $h => $nama) {
            $isi = $nilai[$h] ?? [];
            $baris[] = [
                'nama' => $nama,
                'tutup' => array_sum($isi) == 0,
                'sel' => array_map(function (int $j) use ($isi, $maks, $warna): array {
                    $v = $isi[$j] ?? 0.0;
                    $tingkat = $v <= 0 ? 0 : min(5, (int) ceil($v / $maks * 5));

                    return ['nilai' => $v, 'warna' => $warna[$tingkat], 'gelap' => $tingkat >= 4];
                }, $rentang),
            ];
        }

        return ['jam' => $rentang, 'baris' => $baris, 'warna' => $warna];
    }

    /** @param  list<string|array{0:string}>  $kolom */
    private function tabel(array $kolom, array $baris, string $kosong = 'Tidak ada data.'): View
    {
        return View::make('pos.tabel')->viewData([
            'kolom' => array_map(fn ($k) => is_array($k) ? ['label' => $k[0], 'kanan' => true] : ['label' => $k], $kolom),
            'baris' => array_map(fn (array $sel) => ['sel' => $sel], $baris),
            'kosong' => $kosong,
        ]);
    }
}
