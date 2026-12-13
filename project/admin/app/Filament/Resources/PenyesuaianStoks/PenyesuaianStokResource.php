<?php

namespace App\Filament\Resources\PenyesuaianStoks;

use App\Enums\JenisPenyesuaian;
use App\Enums\JenisPergerakan;
use App\Filament\Resources\PenyesuaianStoks\Pages\ManagePenyesuaianStoks;
use App\Models\PergerakanStok;
use App\Models\Produk;
use BackedEnum;
use Filament\Forms\Components\Radio;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\Textarea;
use Filament\Forms\Components\TextInput;
use Filament\Resources\Resource;
use Filament\Schemas\Components\Grid;
use Filament\Schemas\Components\Text;
use Filament\Schemas\Components\Utilities\Get;
use Filament\Support\Enums\FontWeight;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Table;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Database\Eloquent\Model;
use UnitEnum;

/**
 * Penyesuaian stok (US-16, wireframe W08): daftar pergerakan berjenis
 * penyesuaian dan form "Buat penyesuaian". Pergerakan stok tidak bisa diubah
 * atau dihapus; kesalahan dibetulkan dengan penyesuaian koreksi baru.
 */
class PenyesuaianStokResource extends Resource
{
    protected static ?string $model = PergerakanStok::class;

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedAdjustmentsHorizontal;

    protected static string|UnitEnum|null $navigationGroup = 'Stok';

    protected static ?string $navigationLabel = 'Penyesuaian stok';

    protected static ?int $navigationSort = 2;

    protected static ?string $modelLabel = 'penyesuaian stok';

    protected static ?string $pluralModelLabel = 'Penyesuaian stok';

    protected static ?string $slug = 'penyesuaian-stok';

    /** Pilihan jenis di form (W08). Koreksi dipecah menjadi tambah dan kurang. */
    public const PILIHAN_JENIS = [
        'sisa' => 'Sisa/terbuang',
        'rusak' => 'Rusak',
        'koreksi_tambah' => 'Koreksi tambah',
        'koreksi_kurang' => 'Koreksi kurang',
    ];

    public static function getEloquentQuery(): Builder
    {
        return parent::getEloquentQuery()->where('jenis', JenisPergerakan::Penyesuaian);
    }

    public static function canEdit(Model $record): bool
    {
        return false;
    }

    public static function canDelete(Model $record): bool
    {
        return false;
    }

    /** Pemetaan pilihan form ke jenis penyesuaian dan jumlah bertanda. */
    public static function terjemahkanJenis(string $pilihan, int $jumlah): array
    {
        return match ($pilihan) {
            'sisa' => [JenisPenyesuaian::Sisa, -$jumlah],
            'rusak' => [JenisPenyesuaian::Rusak, -$jumlah],
            'koreksi_tambah' => [JenisPenyesuaian::Koreksi, $jumlah],
            'koreksi_kurang' => [JenisPenyesuaian::Koreksi, -$jumlah],
        };
    }

    /** Form modal "Buat penyesuaian stok". */
    public static function formPenyesuaian(): array
    {
        $stok = fn (Get $get): ?int => filled($get('produk_id')) ? Produk::whereKey($get('produk_id'))->value('stok') : null;

        return [
            Select::make('produk_id')
                ->label('Produk')
                ->options(fn () => Produk::orderBy('nama')->pluck('nama', 'id'))
                ->searchable()
                ->required()
                ->live()
                ->helperText(fn (Get $get): ?string => ($s = $stok($get)) === null ? null : "Stok saat ini: {$s}"),
            Radio::make('jenis')
                ->options(self::PILIHAN_JENIS)
                ->inline()
                ->required()
                ->live(),
            Grid::make(2)->schema([
                TextInput::make('jumlah')
                    ->integer()
                    ->minValue(1)
                    ->maxValue(fn (Get $get): ?int => in_array($get('jenis'), ['koreksi_tambah', null], true) ? 10_000 : $stok($get))
                    ->validationMessages(['max' => 'Jumlah melebihi stok saat ini (:max).'])
                    ->required()
                    ->live(onBlur: true),
                Text::make(function (Get $get) use ($stok): string {
                    $s = $stok($get);
                    if ($s === null || blank($get('jenis')) || ! is_numeric($get('jumlah'))) {
                        return '';
                    }
                    [, $perubahan] = self::terjemahkanJenis($get('jenis'), (int) $get('jumlah'));
                    $baru = $s + $perubahan;

                    return $baru < 0
                        ? "Stok {$s} → −".abs($baru).': stok tidak boleh negatif'
                        : "Stok {$s} → {$baru}";
                })
                    ->weight(FontWeight::SemiBold)
                    ->color(function (Get $get) use ($stok): ?string {
                        $s = $stok($get);
                        if ($s === null || blank($get('jenis')) || ! is_numeric($get('jumlah'))) {
                            return null;
                        }
                        [, $perubahan] = self::terjemahkanJenis($get('jenis'), (int) $get('jumlah'));

                        return $s + $perubahan < 0 ? 'danger' : null;
                    }),
            ]),
            Textarea::make('alasan')
                ->required()
                ->maxLength(255)
                ->rows(3),
        ];
    }

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('id', 'desc')
            ->modifyQueryUsing(fn (Builder $query) => $query->with('produk'))
            ->columns([
                TextColumn::make('waktu')
                    ->dateTime('j M Y, H.i')
                    ->sortable(),
                TextColumn::make('produk.nama')
                    ->label('Produk')
                    ->searchable(),
                TextColumn::make('jenis_penyesuaian')
                    ->label('Jenis')
                    ->badge()
                    ->formatStateUsing(fn (PergerakanStok $record): string => $record->jenis_penyesuaian === JenisPenyesuaian::Koreksi
                        ? ($record->jumlah > 0 ? 'Koreksi tambah' : 'Koreksi kurang')
                        : $record->jenis_penyesuaian->getLabel()),
                TextColumn::make('jumlah')
                    ->formatStateUsing(fn (int $state): string => ($state > 0 ? '+' : '−').number_format(abs($state), 0, ',', '.'))
                    ->color(fn (int $state): string => $state > 0 ? 'success' : 'danger')
                    ->alignEnd(),
                TextColumn::make('keterangan')
                    ->label('Alasan')
                    ->searchable()
                    ->wrap(),
                TextColumn::make('dicatat_oleh')
                    ->label('Admin'),
            ])
            ->emptyStateHeading('Belum ada penyesuaian stok');
    }

    public static function getPages(): array
    {
        return [
            'index' => ManagePenyesuaianStoks::route('/'),
        ];
    }
}
