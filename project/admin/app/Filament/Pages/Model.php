<?php

namespace App\Filament\Pages;

use App\Enums\MetodePrediksi;
use App\Enums\StatusPelatihan;
use App\Models\ModelVersi;
use App\Models\Pengaturan;
use App\Models\Produk;
use App\Services\ApiTidakTersedia;
use App\Services\KlienApi;
use App\Services\PelatihanSedangBerjalan;
use App\Support\Angka;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Facades\Filament;
use Filament\Notifications\Notification;
use Filament\Pages\Page;
use Filament\Schemas\Components\Callout;
use Filament\Schemas\Components\EmbeddedTable;
use Filament\Schemas\Components\Grid;
use Filament\Schemas\Components\Section;
use Filament\Schemas\Components\Text;
use Filament\Schemas\Components\View;
use Filament\Schemas\Schema;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Concerns\InteractsWithTable;
use Filament\Tables\Contracts\HasTable;
use Filament\Tables\Table;
use Illuminate\Support\HtmlString;
use UnitEnum;

/**
 * Model (US-23, US-24, wireframe W17): model aktif, target KS-1, perbandingan
 * metode, simulasi KS-2 dalam unit dan rupiah, metrik per produk, riwayat
 * pelatihan, dan tombol Latih ulang.
 *
 * Panel hanya membaca tabel model_versi. "Latih ulang" memanggil
 * POST /internal/model/latih; worker mengambil antreannya. Selama ada
 * pelatihan antre atau berjalan, halaman memuat ulang dirinya setiap 5 detik.
 */
class Model extends Page implements HasTable
{
    use InteractsWithTable;

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedCpuChip;

    protected static string|UnitEnum|null $navigationGroup = 'Prediksi';

    protected static ?int $navigationSort = 2;

    protected static ?string $title = 'Model';

    protected static ?string $slug = 'model';

    public function getSubheading(): string
    {
        $jam = substr((string) Pengaturan::satu()->jam_pelatihan, 0, 5);

        return 'Pelatihan terjadwal setiap hari pukul '.str_replace(':', '.', $jam).' WIB';
    }

    protected function getHeaderActions(): array
    {
        return [
            Action::make('latihUlang')
                ->label('Latih ulang sekarang')
                ->icon(Heroicon::OutlinedArrowPath)
                ->disabled(fn (): bool => ModelVersi::sedangDiproses() !== null)
                ->requiresConfirmation()
                ->modalHeading('Latih ulang model?')
                ->modalDescription('Pelatihan berjalan di latar belakang sekitar satu menit. Model aktif tetap dipakai sampai model baru lolos uji.')
                ->modalSubmitActionLabel('Mulai pelatihan')
                ->action(fn () => $this->latihUlang()),
        ];
    }

    public function latihUlang(): void
    {
        try {
            $versi = app(KlienApi::class)->latihUlang(Filament::auth()->user()->name);
            Notification::make()->title("Pelatihan {$versi} diantrekan")
                ->body('Status diperbarui otomatis di halaman ini.')->success()->send();
        } catch (PelatihanSedangBerjalan $e) {
            Notification::make()->title('Pelatihan belum bisa dimulai')->body($e->getMessage())->warning()->send();
        } catch (ApiTidakTersedia $e) {
            report($e);
            Notification::make()->title('API tidak terjangkau')->body('Pelatihan tidak dimulai. Coba lagi beberapa saat.')->danger()->send();
        }
    }

    public function content(Schema $schema): Schema
    {
        $aktif = ModelVersi::aktif();

        return $schema->components([
            // wire:poll hanya ada selama pelatihan antre/berjalan; setelah
            // selesai, render berikutnya tanpa atribut ini sehingga polling berhenti.
            // Status dibaca saat render (closure), bukan saat skema dibangun:
            // pada request aksi "Latih ulang", skema sudah dibangun sebelum
            // pelatihan diantrekan, sehingga polling tidak akan pernah mulai.
            Callout::make(fn (): ?string => ($proses = ModelVersi::sedangDiproses()) ? $this->teksProses($proses, ModelVersi::aktif()) : null)
                ->info()
                ->icon(Heroicon::OutlinedArrowPath)
                ->visible(fn (): bool => ModelVersi::sedangDiproses() !== null)
                ->extraAttributes(fn (): array => ModelVersi::sedangDiproses() ? ['wire:poll.5s' => ''] : []),
            Callout::make('Belum ada model aktif')
                ->description('Prediksi memakai metode pembanding sampai ada model yang lolos uji. Jalankan pelatihan dengan tombol Latih ulang sekarang.')
                ->warning()
                ->visible($aktif === null),
            Grid::make(['lg' => 2])->schema([
                Section::make('Model aktif: '.($aktif?->versi ?? '–'))->schema([$this->ringkasanModel($aktif)]),
                Section::make('Target KS-1 (periode uji 8 minggu)')->schema($this->targetKs1($aktif)),
            ])->visible($aktif !== null),
            Grid::make(['lg' => 2])->schema([
                Section::make('Perbandingan metode')
                    ->description('Periode uji '.$this->periodeUji($aktif).', prediksi h+1 sampai h+7')
                    ->schema([$this->perbandinganMetode($aktif)]),
                Section::make('Simulasi sisa dan kekurangan (KS-2, k = '.Angka::desimal($aktif?->metrik['ks2']['k'] ?? null, 1).')')
                    ->description('Kekurangan dihitung dari penjualan tercatat; permintaan saat produk habis tidak terekam.')
                    ->schema($this->simulasiKs2($aktif)),
            ])->visible($aktif !== null),
            Section::make('Metrik per produk')
                ->description('Produk yang terjual pada periode uji. Metode pada periode uji mengikuti kelayakan produk sebelum uji. Model final menilai ulang kelayakan dengan data terbaru.')
                ->collapsible()
                ->collapsed()
                ->schema([$this->metrikPerProduk($aktif)])
                ->visible($aktif !== null),
            Section::make('Riwayat pelatihan')->schema([EmbeddedTable::make()]),
        ]);
    }

    public function table(Table $table): Table
    {
        return $table
            ->query(ModelVersi::query()->terbaru())
            ->columns([
                TextColumn::make('nomor')->label('Versi')->formatStateUsing(fn ($state) => "v{$state}"),
                TextColumn::make('created_at')->label('Waktu')->dateTime('j M, H.i'),
                TextColumn::make('pemicu')->label('Pemicu')->state(fn (ModelVersi $r) => $r->labelPemicu()),
                TextColumn::make('status')->label('Status')->badge()
                    ->formatStateUsing(fn (ModelVersi $r) => $this->labelStatus($r))
                    ->color(fn (ModelVersi $r) => $this->warnaStatus($r)),
                TextColumn::make('wape')->label('WAPE')->alignEnd()
                    ->state(fn (ModelVersi $r) => Angka::persen($r->wapeModel())),
                TextColumn::make('catatan')->label('Keterangan')->wrap()->placeholder('–')
                    ->state(fn (ModelVersi $r) => $r->status->sedangDiproses()
                        ? ($r->status === StatusPelatihan::Antre ? 'Menunggu worker' : 'Melatih dan menguji model')
                        : $r->catatan),
            ])
            ->paginated([5, 10, 25])
            ->defaultPaginationPageOption(5)
            ->emptyStateHeading('Belum ada pelatihan')
            ->emptyStateIcon(null);
    }

    private function teksProses(ModelVersi $proses, ?ModelVersi $aktif): string
    {
        $status = $proses->status === StatusPelatihan::Antre ? 'antre' : 'sedang berjalan';
        $mulai = $proses->mulai_latih ?? $proses->created_at;
        $teks = "Pelatihan {$proses->versi} {$status} (dimulai ".lcfirst($proses->labelPemicu()).' '.$mulai->format('H.i').')';

        return $teks.($aktif ? " · model {$aktif->versi} tetap dipakai sampai {$proses->versi} lolos uji" : '');
    }

    private function labelStatus(ModelVersi $r): string
    {
        if ($r->status !== StatusPelatihan::Selesai) {
            return $r->status->getLabel();
        }
        if ($r->aktif) {
            return 'Selesai · aktif';
        }

        return str_starts_with((string) $r->catatan, 'Tidak diaktifkan') ? 'Ditolak' : 'Selesai';
    }

    private function warnaStatus(ModelVersi $r): string
    {
        return match (true) {
            $r->status !== StatusPelatihan::Selesai => $r->status->getColor(),
            $r->aktif => 'success',
            str_starts_with((string) $r->catatan, 'Tidak diaktifkan') => 'warning',
            default => 'gray',
        };
    }

    private function periodeUji(?ModelVersi $m): string
    {
        [$mulai, $sampai] = $m?->metrik['periode_uji'] ?? [null, null];

        return Angka::tanggal($mulai, 'j M').'–'.Angka::tanggal($sampai, 'j M Y');
    }

    private function ringkasanModel(?ModelVersi $m): View
    {
        $metrik = $m?->metrik ?? [];
        $mulai = $m?->mulai_latih;
        $selesai = $m?->selesai_latih;

        return View::make('pos.kv')->viewData(['baris' => [
            'Algoritma' => 'LightGBM global (lag ≥ 7 hari)',
            'Dilatih' => $mulai ? $mulai->translatedFormat('j M Y, H.i').'–'.$selesai?->format('H.i').' WIB' : '–',
            'Durasi' => isset($metrik['durasi_detik']) ? Angka::desimal($metrik['durasi_detik']).' detik' : '–',
            'Rentang data' => Angka::tanggal($m?->data_mulai).' – '.Angka::tanggal($m?->data_sampai),
            'Baris latih' => Angka::bulat($m?->jumlah_data).' baris produk-hari',
            'Produk dalam uji model' => Angka::bulat($metrik['produk_dimodelkan'] ?? null).' dari '.Angka::bulat($metrik['produk_aktif'] ?? null).' produk aktif',
            'Produk model final' => Angka::bulat($metrik['produk_model_final'] ?? null),
            'Prediksi mulai' => Angka::tanggal($metrik['prediksi_mulai'] ?? null),
        ]]);
    }

    private function targetKs1(?ModelVersi $m): array
    {
        $ks1 = $m?->metrik['ks1'] ?? null;
        if (! $ks1) {
            return [Text::make('Metrik belum tersedia.')->color('gray')];
        }
        $pembanding = MetodePrediksi::tryFrom($ks1['pembanding_terbaik'])?->label() ?? $ks1['pembanding_terbaik'];
        $teks = Angka::persen($ks1['perbaikan'], 1).' lebih baik dari '.strtolower($pembanding).' (target ≥ '.Angka::persen($ks1['target'], 0).')';

        return [
            View::make('pos.dua-angka')->viewData([
                'kiri' => ['WAPE model', Angka::persen($ks1['wape_model'])],
                'kanan' => ['Pembanding terbaik ('.strtolower($pembanding).')', Angka::persen($ks1['wape_pembanding_terbaik'])],
            ]),
            Callout::make($ks1['tercapai'] ? "✓ {$teks}" : "✗ {$teks}")
                ->color($ks1['tercapai'] ? 'success' : 'danger'),
        ];
    }

    private function perbandinganMetode(?ModelVersi $m): View
    {
        $data = $m?->metrik['keseluruhan'] ?? [];
        $baris = [];
        foreach (MetodePrediksi::cases() as $metode) {
            $d = $data[$metode->value] ?? null;
            if (! $d) {
                continue;
            }
            $baris[] = [
                'tebal' => $metode === MetodePrediksi::Model,
                'sel' => [
                    $metode === MetodePrediksi::Model ? "LightGBM ({$m->versi})" : $metode->label(),
                    Angka::persen($d['wape']),
                    Angka::desimal($d['mae']),
                    Angka::bertanda($d['bias'] * 100, 1).'%',
                ],
            ];
        }

        return $this->tabel(['Metode', ['WAPE'], ['MAE'], ['Bias']], $baris);
    }

    private function simulasiKs2(?ModelVersi $m): array
    {
        $ks2 = $m?->metrik['ks2'] ?? null;
        if (! $ks2) {
            return [Text::make('Simulasi belum tersedia.')->color('gray')];
        }
        $baris = [];
        foreach (MetodePrediksi::cases() as $metode) {
            $r = $ks2['ringkasan'][$metode->value] ?? null;
            if (! $r) {
                continue;
            }
            $baris[] = [
                'tebal' => $metode === MetodePrediksi::Model,
                'sel' => [
                    $metode === MetodePrediksi::Model ? "LightGBM ({$m->versi})" : $metode->label(),
                    Angka::bulat($r['unit_sisa']).' · '.Angka::rupiahRingkas($r['rp_sisa']),
                    Angka::bulat($r['unit_kurang']).' · '.Angka::rupiahRingkas($r['rp_kurang']),
                    Angka::bulat($r['unit_total']).' · '.Angka::rupiahRingkas($r['rp_total']),
                ],
            ];
        }
        $pembanding = MetodePrediksi::tryFrom($ks2['pembanding_terbaik'])?->label() ?? $ks2['pembanding_terbaik'];
        $teks = 'Sisa + kurang '.Angka::persen($ks2['pengurangan'], 1).' lebih sedikit daripada '.strtolower($pembanding);

        return [
            $this->tabel(['Metode', ['Sisa'], ['Kurang'], ['Sisa + kurang']], $baris),
            Callout::make($ks2['tercapai'] ? "✓ {$teks}" : "✗ {$teks}")->color($ks2['tercapai'] ? 'success' : 'danger'),
        ];
    }

    private function metrikPerProduk(?ModelVersi $m): View
    {
        $semua = $m?->metrik['per_produk_semua'] ?? [];
        $dimodelkan = array_flip(array_map('intval', $m?->parameter['produk_model'] ?? []));
        $pembanding = $m?->metrik['pembanding_sistem'] ?? 'rata_rata_7';
        $nama = Produk::query()->whereIn('id', array_keys($semua))->pluck('nama', 'id');

        $baris = collect($semua)
            ->filter(fn (array $d) => collect($d)->contains(fn ($x) => $x['wape'] !== null))
            ->map(function (array $d, $id) use ($dimodelkan, $pembanding, $nama) {
                $pakai = isset($dimodelkan[(int) $id]) ? 'model' : $pembanding;
                $dipakai = $d[$pakai] ?? [];

                return [
                    'urut' => [isset($dimodelkan[(int) $id]) ? 0 : 1, $nama[$id] ?? ''],
                    'sel' => [
                        $nama[$id] ?? "Produk #{$id}",
                        $pakai === 'model' ? 'LightGBM' : new HtmlString('<span class="pos-label">Pembanding: '.e(strtolower(MetodePrediksi::from($pakai)->label())).'</span>'),
                        Angka::persen($d['model']['wape'] ?? null),
                        Angka::persen($d['seasonal_naive']['wape'] ?? null),
                        Angka::persen($d['rata_rata_7']['wape'] ?? null),
                        Angka::desimal($dipakai['mae'] ?? null, 2),
                        isset($dipakai['bias']) ? Angka::bertanda($dipakai['bias'] * 100, 1).'%' : '–',
                    ],
                ];
            })
            ->sortBy([['urut.0', 'asc'], ['urut.1', 'asc']])
            ->values()
            ->all();

        return $this->tabel(['Produk', 'Metode saat uji', ['WAPE LightGBM'], ['WAPE seasonal naive'], ['WAPE rata-rata 7'], ['MAE'], ['Bias']], $baris);
    }

    /** @param  list<string|array{0:string}>  $kolom  kolom dalam array = rata kanan */
    private function tabel(array $kolom, array $baris): View
    {
        return View::make('pos.tabel')->viewData([
            'kolom' => array_map(fn ($k) => is_array($k) ? ['label' => $k[0], 'kanan' => true] : ['label' => $k], $kolom),
            'baris' => $baris,
        ]);
    }
}
