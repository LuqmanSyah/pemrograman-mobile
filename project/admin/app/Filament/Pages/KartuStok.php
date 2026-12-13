<?php

namespace App\Filament\Pages;

use App\Models\PergerakanStok;
use App\Models\Produk;
use BackedEnum;
use Filament\Forms\Components\DatePicker;
use Filament\Forms\Components\Select;
use Filament\Pages\Page;
use Filament\Schemas\Components\EmbeddedSchema;
use Filament\Schemas\Components\EmbeddedTable;
use Filament\Schemas\Components\Grid;
use Filament\Schemas\Components\Section;
use Filament\Schemas\Components\Text;
use Filament\Schemas\Schema;
use Filament\Support\Enums\FontWeight;
use Filament\Support\Enums\TextSize;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Concerns\InteractsWithTable;
use Filament\Tables\Contracts\HasTable;
use Filament\Tables\Table;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Support\Carbon;
use Livewire\Attributes\Url;
use UnitEnum;

/**
 * Kartu stok (US-18, wireframe W10): riwayat pergerakan stok satu produk
 * dalam rentang tanggal, beserta saldo awal, masuk, keluar, dan saldo akhir.
 *
 * Baris diurutkan menurut id. Saldo setiap baris dihitung saat baris produk
 * dikunci, jadi urutan id adalah urutan saldo yang sebenarnya; waktu hanya
 * ditampilkan. Bila rentang sampai hari ini, saldo akhir dicocokkan dengan
 * stok produk (KS-3) dan selisihnya ditampilkan sebagai peringatan.
 */
class KartuStok extends Page implements HasTable
{
    use InteractsWithTable;

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedClipboardDocumentList;

    protected static string|UnitEnum|null $navigationGroup = 'Stok';

    protected static ?int $navigationSort = 4;

    protected static ?string $title = 'Kartu stok';

    protected static ?string $slug = 'kartu-stok';

    /** Produk yang dipilih; bisa dibuka langsung dari halaman Ubah produk (?produk=ID). */
    #[Url(as: 'produk')]
    public ?int $produkId = null;

    /** @var array<string, mixed>|null */
    public ?array $filter = [];

    public function mount(): void
    {
        $this->produkId ??= Produk::query()->orderByDesc('stok')->orderBy('nama')->value('id');
        $this->filterForm->fill([
            'produk_id' => $this->produkId,
            'mulai' => today()->subDays(6)->toDateString(),
            'sampai' => today()->toDateString(),
        ]);
    }

    public function filterForm(Schema $schema): Schema
    {
        return $schema
            ->statePath('filter')
            ->columns(['md' => 4])
            ->components([
                Select::make('produk_id')
                    ->label('Produk')
                    ->options(fn () => Produk::orderBy('nama')->pluck('nama', 'id'))
                    ->searchable()
                    ->required()
                    ->selectablePlaceholder(false)
                    ->live()
                    ->afterStateUpdated(function (?int $state): void {
                        $this->produkId = $state;
                        $this->resetPage();
                    })
                    ->columnSpan(['md' => 2]),
                DatePicker::make('mulai')
                    ->label('Dari tanggal')
                    ->native(false)
                    ->displayFormat('j M Y')
                    ->maxDate(fn () => $this->filter['sampai'] ?? null)
                    ->required()
                    ->live()
                    ->afterStateUpdated(fn () => $this->resetPage()),
                DatePicker::make('sampai')
                    ->label('Sampai tanggal')
                    ->native(false)
                    ->displayFormat('j M Y')
                    ->minDate(fn () => $this->filter['mulai'] ?? null)
                    ->required()
                    ->live()
                    ->afterStateUpdated(fn () => $this->resetPage()),
            ]);
    }

    public function content(Schema $schema): Schema
    {
        return $schema->components([
            EmbeddedSchema::make('filterForm'),
            Grid::make(['default' => 2, 'lg' => 4])
                ->schema(fn (): array => $this->kartuRingkasan()),
            Text::make(fn (): ?string => $this->peringatanSelisih())
                ->color('danger')
                ->weight(FontWeight::SemiBold)
                ->visible(fn (): bool => $this->peringatanSelisih() !== null),
            EmbeddedTable::make(),
        ]);
    }

    public function table(Table $table): Table
    {
        return $table
            ->query(fn (): Builder => $this->queryRentang()->with('transaksi'))
            ->defaultSort('id', 'desc')
            ->columns([
                TextColumn::make('waktu')
                    ->dateTime('j M Y, H.i'),
                TextColumn::make('jenis')
                    ->badge()
                    ->formatStateUsing(fn (PergerakanStok $record): string => $record->labelJenis()),
                TextColumn::make('jumlah')
                    ->formatStateUsing(fn (int $state): string => ($state > 0 ? '+' : '−').number_format(abs($state), 0, ',', '.'))
                    ->color(fn (int $state): string => $state > 0 ? 'success' : 'danger')
                    ->alignEnd(),
                TextColumn::make('saldo')
                    ->numeric(thousandsSeparator: '.')
                    ->weight(FontWeight::SemiBold)
                    ->alignEnd(),
                TextColumn::make('referensi')
                    ->label('Referensi')
                    ->state(fn (PergerakanStok $record): string => $record->referensi())
                    ->wrap(),
            ])
            ->emptyStateHeading('Tidak ada pergerakan stok')
            ->emptyStateDescription('Produk ini tidak punya pergerakan stok pada rentang tanggal yang dipilih.')
            ->paginated([10, 25, 50])
            ->defaultPaginationPageOption(25);
    }

    /** Pergerakan produk terpilih dalam rentang tanggal (inklusif). */
    private function queryRentang(): Builder
    {
        [$mulai, $sampai] = $this->rentang();

        return PergerakanStok::query()
            ->where('produk_id', $this->produkId ?? 0)
            ->whereBetween('waktu', [$mulai, $sampai]);
    }

    /** @return array{0: Carbon, 1: Carbon} */
    private function rentang(): array
    {
        $mulai = Carbon::parse($this->filter['mulai'] ?? today())->startOfDay();
        $sampai = Carbon::parse($this->filter['sampai'] ?? today())->endOfDay();

        return [$mulai, $sampai];
    }

    /** @return array{awal: int, masuk: int, keluar: int, akhir: int} */
    public function ringkasan(): array
    {
        [$mulai] = $this->rentang();
        $awal = (int) (PergerakanStok::query()
            ->where('produk_id', $this->produkId ?? 0)
            ->where('waktu', '<', $mulai)
            ->orderByDesc('id')
            ->value('saldo') ?? 0);

        $rentang = $this->queryRentang();
        $masuk = (int) (clone $rentang)->where('jumlah', '>', 0)->sum('jumlah');
        $keluar = (int) (clone $rentang)->where('jumlah', '<', 0)->sum('jumlah');
        $akhir = (clone $rentang)->orderByDesc('id')->value('saldo');

        return [
            'awal' => $awal,
            'masuk' => $masuk,
            'keluar' => $keluar,
            'akhir' => $akhir === null ? $awal : (int) $akhir,
        ];
    }

    private function kartuRingkasan(): array
    {
        $r = $this->ringkasan();
        $angka = fn (int $n, bool $bertanda = false): string => ($bertanda && $n > 0 ? '+' : ($n < 0 ? '−' : ''))
            .number_format(abs($n), 0, ',', '.');

        return collect([
            'Saldo awal' => $angka($r['awal']),
            'Masuk' => $angka($r['masuk'], true),
            'Keluar' => $angka($r['keluar']),
            'Saldo akhir' => $angka($r['akhir']),
        ])->map(fn (string $nilai, string $label): Section => Section::make()
            ->compact()
            ->schema([
                Text::make($label)->color('gray')->size('sm'),
                Text::make($nilai)->size(TextSize::Large)->weight(FontWeight::Bold),
            ]))->values()->all();
    }

    /** Pemeriksaan KS-3: hanya bermakna bila rentang mencakup hari ini. */
    private function peringatanSelisih(): ?string
    {
        [, $sampai] = $this->rentang();
        $produk = Produk::find($this->produkId);
        if (! $produk || $sampai->lt(now())) {
            return null;
        }
        $akhir = $this->ringkasan()['akhir'];

        return $akhir === $produk->stok
            ? null
            : "Saldo akhir kartu stok ({$akhir}) berbeda dengan stok produk ({$produk->stok}).";
    }
}
