<?php

namespace App\Filament\Pages;

use App\Enums\JenisPergerakan;
use App\Models\PergerakanStok;
use App\Models\Produk;
use App\Services\ApiTidakTersedia;
use App\Services\KlienApi;
use App\Services\LayananStok;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Facades\Filament;
use Filament\Forms\Components\Repeater;
use Filament\Forms\Components\Repeater\TableColumn;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\TextInput;
use Filament\Notifications\Notification;
use Filament\Pages\Page;
use Filament\Schemas\Components\Actions;
use Filament\Schemas\Components\EmbeddedSchema;
use Filament\Schemas\Components\Flex;
use Filament\Schemas\Components\Form;
use Filament\Schemas\Components\Grid;
use Filament\Schemas\Components\Section;
use Filament\Schemas\Components\Text;
use Filament\Schemas\Components\Utilities\Get;
use Filament\Schemas\Schema;
use Filament\Support\Enums\Alignment;
use Filament\Support\Enums\FontWeight;
use Filament\Support\Icons\Heroicon;
use Illuminate\Support\Carbon;
use Illuminate\Support\Facades\DB;
use UnitEnum;

/**
 * Produksi (US-15, wireframe W07): hasil produksi pagi untuk banyak produk
 * sekaligus. Semua baris disimpan dalam satu transaksi lewat LayananStok.
 *
 * Tanggal produksi selalu hari ini: pergerakan dicatat dengan waktu saat
 * disimpan, sehingga urutan saldo kartu stok sama dengan urutan waktu.
 *
 * Kolom Rekomendasi dan tombol "Isi dari rekomendasi" (US-15 KP 2, M5)
 * memakai GET /internal/rekomendasi untuk hari ini: rumusnya hanya ada di
 * backend (layanan/rekomendasi.py), jadi angkanya sama dengan halaman
 * Prediksi & rekomendasi dan aplikasi pemilik.
 */
class Produksi extends Page
{
    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedArchiveBoxArrowDown;

    protected static string|UnitEnum|null $navigationGroup = 'Stok';

    protected static ?int $navigationSort = 1;

    protected static ?string $title = 'Produksi';

    protected static ?string $slug = 'produksi';

    /** @var array<string, mixed>|null */
    public ?array $data = [];

    /**
     * Rekomendasi hari ini per produk: [produk_id => jumlah], urutan dari
     * jumlah terbesar. null bila API tidak terjangkau.
     *
     * @var array<int, int>|null
     */
    public ?array $rekomendasi = [];

    public function getSubheading(): string
    {
        return 'Catat hasil produksi pagi sebelum toko buka';
    }

    public function mount(): void
    {
        $this->form->fill();
        $this->rekomendasi = $this->muatRekomendasi();
    }

    /** @return array<int, int>|null */
    private function muatRekomendasi(): ?array
    {
        try {
            return collect(app(KlienApi::class)->rekomendasi(today()->toDateString()))
                ->mapWithKeys(fn (array $r): array => [(int) $r['produk_id'] => (int) $r['jumlah']])
                ->all();
        } catch (ApiTidakTersedia $e) {
            report($e);

            return null;
        }
    }

    /** Mengganti isi form dengan produk yang rekomendasinya lebih dari nol. */
    public function isiDariRekomendasi(): void
    {
        $this->rekomendasi = $this->muatRekomendasi();
        if ($this->rekomendasi === null) {
            Notification::make()->title('Rekomendasi tidak dapat dimuat')
                ->body('API tidak terjangkau. Isi jumlah produksi secara manual.')->danger()->send();

            return;
        }
        $aktif = Produk::aktif()->pluck('id')->flip();
        $baris = collect($this->rekomendasi)
            ->filter(fn (int $jumlah, int $id) => $jumlah > 0 && $aktif->has($id))
            ->map(fn (int $jumlah, int $id) => ['produk_id' => $id, 'jumlah' => $jumlah])
            ->values();
        if ($baris->isEmpty()) {
            Notification::make()->title('Tidak ada rekomendasi untuk hari ini')
                ->body('Belum ada prediksi hari ini, hari ini hari tutup, atau stok layak jual sudah mencukupi.')->warning()->send();

            return;
        }
        $this->form->fill(['baris' => $baris->all()]);
        Notification::make()->title('Form diisi dari rekomendasi')
            ->body("{$baris->count()} produk · {$baris->sum('jumlah')} pcs. Ubah jumlahnya bila perlu sebelum menyimpan.")
            ->success()->send();
    }

    public function form(Schema $schema): Schema
    {
        return $schema
            ->statePath('data')
            ->components([
                Flex::make([
                    Text::make(fn (): string => 'Tanggal produksi: '.now()->translatedFormat('l, j M Y'))
                        ->weight(FontWeight::SemiBold),
                    Actions::make([
                        Action::make('isiDariRekomendasi')
                            ->label('Isi dari rekomendasi')
                            ->icon(Heroicon::OutlinedSparkles)
                            ->outlined()
                            // Konfirmasi hanya bila sudah ada baris yang dipilih produknya.
                            // modalHidden, bukan requiresConfirmation(closure): Filament
                            // tetap membuka modal bila aksi punya modalHeading sendiri.
                            ->requiresConfirmation()
                            ->modalHidden(fn (): bool => ! collect($this->data['baris'] ?? [])->contains(fn ($b) => filled($b['produk_id'] ?? null)))
                            ->modalHeading('Ganti isi form?')
                            ->modalDescription('Baris yang sudah diisi diganti dengan rekomendasi produksi hari ini.')
                            ->modalSubmitActionLabel('Ganti')
                            ->action(fn () => $this->isiDariRekomendasi()),
                    ])->grow(false),
                ])->verticallyAlignCenter(),
                Repeater::make('baris')
                    ->hiddenLabel()
                    ->table([
                        TableColumn::make('Produk')->markAsRequired(),
                        TableColumn::make('Rekomendasi')->width('140px')->alignment(Alignment::End),
                        TableColumn::make('Jumlah')->markAsRequired()->width('160px')->alignment(Alignment::End),
                    ])
                    ->schema([
                        Select::make('produk_id')
                            ->label('Produk')
                            ->placeholder('Pilih produk')
                            ->options(fn () => Produk::aktif()->orderBy('nama')->pluck('nama', 'id'))
                            ->searchable()
                            ->required()
                            ->distinct()
                            ->disableOptionsWhenSelectedInSiblingRepeaterItems()
                            ->live(),
                        Text::make(fn (Get $get): string => $this->rekomendasi === null
                            ? '?'
                            : (filled($get('produk_id')) ? (string) ($this->rekomendasi[(int) $get('produk_id')] ?? 0) : '–'))
                            ->extraAttributes(['style' => 'display:block;text-align:end']),
                        TextInput::make('jumlah')
                            ->label('Jumlah')
                            ->integer()
                            ->minValue(1)
                            ->maxValue(10_000)
                            ->required()
                            ->extraInputAttributes(['style' => 'text-align:end'])
                            ->live(onBlur: true),
                    ])
                    ->defaultItems(1)
                    ->minItems(1)
                    ->reorderable(false)
                    ->addActionLabel('Tambah baris')
                    ->live(),
                Text::make(function (Get $get): string {
                    $baris = collect($get('baris') ?? [])->filter(fn ($b) => filled($b['produk_id'] ?? null));

                    return "{$baris->count()} produk · ".(int) $baris->sum(fn ($b) => (int) ($b['jumlah'] ?? 0)).' pcs';
                })
                    ->weight(FontWeight::SemiBold)
                    ->extraAttributes(['style' => 'display:block;text-align:end']),
            ]);
    }

    public function content(Schema $schema): Schema
    {
        return $schema->components([
            Grid::make(['lg' => 3])->schema([
                Section::make()
                    ->columnSpan(['lg' => 2])
                    ->schema([
                        Form::make([EmbeddedSchema::make('form')])
                            ->id('form')
                            ->livewireSubmitHandler('simpan')
                            ->footer([
                                Actions::make([
                                    Action::make('simpan')
                                        ->label('Simpan produksi')
                                        ->submit('simpan'),
                                ]),
                            ]),
                    ]),
                Section::make('Produksi terakhir')
                    ->columnSpan(['lg' => 1])
                    ->schema(fn (): array => $this->ringkasanProduksiTerakhir()),
            ]),
        ]);
    }

    public function simpan(): void
    {
        $data = $this->form->getState();
        $jumlahPerProduk = collect($data['baris'])
            ->mapWithKeys(fn (array $b): array => [(int) $b['produk_id'] => (int) $b['jumlah']])
            ->all();

        app(LayananStok::class)->catatProduksi($jumlahPerProduk, Filament::auth()->user()->name);

        Notification::make()
            ->title('Produksi tersimpan')
            ->body(count($jumlahPerProduk).' produk · '.array_sum($jumlahPerProduk).' pcs masuk ke stok.')
            ->success()
            ->send();

        $this->form->fill();
    }

    /** Lima tanggal produksi terakhir (panel kanan W07). */
    private function ringkasanProduksiTerakhir(): array
    {
        $hari = PergerakanStok::query()
            ->where('jenis', JenisPergerakan::Produksi)
            ->selectRaw('DATE(waktu) AS tanggal, COUNT(DISTINCT produk_id) AS produk, SUM(jumlah) AS pcs')
            ->selectRaw('GROUP_CONCAT(DISTINCT dicatat_oleh ORDER BY dicatat_oleh SEPARATOR ", ") AS admin')
            ->groupBy(DB::raw('DATE(waktu)'))
            ->orderByDesc('tanggal')
            ->limit(5)
            ->get();

        if ($hari->isEmpty()) {
            return [Text::make('Belum ada produksi yang dicatat.')->color('gray')];
        }

        return $hari->map(fn ($h): Grid => Grid::make(1)->gap(false)->schema([
            Text::make(Carbon::parse($h->tanggal)->translatedFormat('D, j M'))->weight(FontWeight::SemiBold),
            Text::make("{$h->produk} produk · ".number_format($h->pcs, 0, ',', '.')." pcs · {$h->admin}")->color('gray')->size('sm'),
        ]))->all();
    }
}
