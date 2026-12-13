<?php

namespace App\Filament\Resources\Produks;

use App\Filament\Pages\KartuStok;
use App\Filament\Resources\Produks\Pages\CreateProduk;
use App\Filament\Resources\Produks\Pages\EditProduk;
use App\Filament\Resources\Produks\Pages\ListProduks;
use App\Models\Kategori;
use App\Models\Produk;
use App\Support\Rupiah;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Actions\BulkAction;
use Filament\Actions\BulkActionGroup;
use Filament\Actions\EditAction;
use Filament\Forms\Components\FileUpload;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\TextInput;
use Filament\Forms\Components\Toggle;
use Filament\Infolists\Components\TextEntry;
use Filament\Notifications\Notification;
use Filament\Resources\Resource;
use Filament\Schemas\Components\Actions;
use Filament\Schemas\Components\Group;
use Filament\Schemas\Components\Section;
use Filament\Schemas\Components\Text;
use Filament\Schemas\Schema;
use Filament\Support\Icons\Heroicon;
use Filament\Support\RawJs;
use Filament\Tables\Columns\ImageColumn;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Columns\ToggleColumn;
use Filament\Tables\Filters\SelectFilter;
use Filament\Tables\Table;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Database\Eloquent\Collection;
use Illuminate\Support\Facades\DB;
use UnitEnum;

/**
 * Produk (US-05, wireframe W03 dan W04).
 *
 * Stok tidak bisa diubah dari form ini; stok hanya berubah lewat halaman
 * Produksi, Penyesuaian stok, dan Sisa akhir hari (LayananStok).
 */
class ProdukResource extends Resource
{
    protected static ?string $model = Produk::class;

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedCube;

    protected static string|UnitEnum|null $navigationGroup = 'Master data';

    protected static ?string $navigationLabel = 'Produk';

    protected static ?int $navigationSort = 1;

    protected static ?string $modelLabel = 'produk';

    protected static ?string $pluralModelLabel = 'Produk';

    protected static ?string $slug = 'produk';

    protected static ?string $recordTitleAttribute = 'nama';

    /** Unggah foto (US-05 KP 5): dipotong persegi dan diperkecil di browser sebelum dikirim. */
    public static function inputFoto(): FileUpload
    {
        return FileUpload::make('foto')
            ->hiddenLabel()
            ->image()
            ->acceptedFileTypes(['image/jpeg', 'image/png', 'image/webp'])
            ->maxSize(2048)
            ->disk(Produk::DISK_FOTO)
            ->directory(Produk::FOLDER_FOTO)
            ->visibility('public')
            // Rasio 1:1 juga divalidasi di server (aturan dimensions), sehingga
            // berkas yang lolos tanpa dipotong browser tetap ditolak.
            ->imageAspectRatio('1:1')
            ->automaticallyCropImagesToAspectRatio()
            ->automaticallyResizeImagesToWidth('600')
            ->automaticallyResizeImagesToHeight('600')
            ->imagePreviewHeight('160')
            ->helperText('JPG, PNG, atau WebP, maks. 2 MB. Dipotong persegi saat diunggah.');
    }

    public static function form(Schema $schema): Schema
    {
        return $schema
            ->components([
                Section::make('Data produk')
                    ->columns(2)
                    ->columnSpan(['lg' => 2])
                    ->schema([
                        TextInput::make('nama')
                            ->required()
                            ->maxLength(100)
                            ->unique(ignoreRecord: true)
                            ->helperText('Harus unik.')
                            ->columnSpanFull(),
                        Select::make('kategori_id')
                            ->label('Kategori')
                            ->relationship(
                                'kategori',
                                'nama',
                                // Kategori nonaktif tidak ditawarkan, kecuali kategori produk ini sendiri.
                                modifyQueryUsing: fn (Builder $query, ?Produk $record) => $query
                                    ->where(fn (Builder $q) => $q->where('aktif', true)->orWhere('id', $record?->kategori_id))
                                    ->orderBy('urutan')
                                    ->orderBy('nama'),
                            )
                            ->searchable()
                            ->preload()
                            ->required(),
                        TextInput::make('harga')
                            ->label('Harga jual')
                            ->prefix('Rp')
                            ->mask(RawJs::make('$money($input, \',\', \'.\', 0)'))
                            ->stripCharacters('.')
                            ->integer()
                            ->minValue(1)
                            ->maxValue(100_000_000)
                            ->required()
                            ->helperText('Perubahan harga hanya berlaku untuk transaksi baru.'),
                        TextInput::make('umur_simpan_hari')
                            ->label('Umur simpan (hari)')
                            ->integer()
                            ->minValue(1)
                            ->maxValue(365)
                            ->default(1)
                            ->required()
                            ->helperText('Produk berumur 1 hari masuk daftar Sisa akhir hari.'),
                        Toggle::make('aktif')
                            ->default(true)
                            ->inline(false)
                            ->helperText('Produk nonaktif tidak tampil di kasir dan tidak diprediksi.'),
                    ]),
                Group::make([
                    Section::make('Foto')
                        ->schema([self::inputFoto()]),
                    Section::make('Ringkasan')
                        ->visibleOn('edit')
                        ->schema([
                            TextEntry::make('stok')
                                ->label('Stok saat ini')
                                ->inlineLabel()
                                ->numeric(thousandsSeparator: '.'),
                            TextEntry::make('terjual_30_hari')
                                ->label('Terjual 30 hari')
                                ->inlineLabel()
                                ->state(fn (Produk $record): string => number_format(self::terjual30Hari($record), 0, ',', '.').' unit'),
                            TextEntry::make('created_at')
                                ->label('Dibuat')
                                ->inlineLabel()
                                ->date('j M Y'),
                            Text::make(fn (Produk $record): string => $record->bisaDihapus()
                                ? 'Belum pernah terjual dan belum punya kartu stok: masih bisa dihapus.'
                                : 'Sudah pernah terjual atau punya kartu stok: tidak dapat dihapus, hanya dinonaktifkan.')
                                ->color('gray')
                                ->size('sm'),
                            Actions::make([
                                Action::make('kartuStok')
                                    ->label('Kartu stok produk ini')
                                    ->link()
                                    ->icon(Heroicon::OutlinedArrowRight)
                                    ->iconPosition('after')
                                    ->url(fn (Produk $record): string => KartuStok::getUrl(['produk' => $record->id])),
                            ]),
                        ]),
                ])->columnSpan(['lg' => 1]),
            ])
            ->columns(['lg' => 3]);
    }

    /** Unit terjual 30 hari terakhir dari transaksi lunas (ringkasan W04). */
    public static function terjual30Hari(Produk $produk): int
    {
        return (int) DB::table('transaksi_item')
            ->join('transaksi', 'transaksi.id', '=', 'transaksi_item.transaksi_id')
            ->where('transaksi_item.produk_id', $produk->id)
            ->where('transaksi.status', 'lunas')
            ->where('transaksi.waktu', '>=', now()->subDays(30))
            ->sum('transaksi_item.jumlah');
    }

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('nama')
            ->modifyQueryUsing(fn (Builder $query) => $query->with('kategori'))
            ->columns([
                ImageColumn::make('foto')
                    ->disk(Produk::DISK_FOTO)
                    ->imageSize(40)
                    ->square()
                    ->extraImgAttributes(['class' => 'rounded-lg', 'loading' => 'lazy'])
                    ->defaultImageUrl(asset('images/produk-pengganti.svg')),
                TextColumn::make('nama')
                    ->searchable()
                    ->sortable(),
                TextColumn::make('kategori.nama')
                    ->label('Kategori')
                    ->sortable()
                    // Produk hasil impor yang belum dikategorikan ditandai (W03).
                    ->badge(fn (?string $state): bool => $state === Kategori::BELUM_DIKATEGORIKAN)
                    ->color(fn (?string $state): ?string => $state === Kategori::BELUM_DIKATEGORIKAN ? 'warning' : null),
                TextColumn::make('harga')
                    ->formatStateUsing(fn (int $state): string => Rupiah::format($state))
                    ->alignEnd()
                    ->sortable(),
                TextColumn::make('stok')
                    ->numeric(thousandsSeparator: '.')
                    ->alignEnd()
                    ->sortable(),
                TextColumn::make('umur_simpan_hari')
                    ->label('Umur simpan')
                    ->formatStateUsing(fn (int $state): string => "{$state} hari")
                    ->sortable(),
                ToggleColumn::make('aktif'),
            ])
            ->filters([
                SelectFilter::make('kategori_id')
                    ->label('Kategori')
                    ->relationship('kategori', 'nama', fn (Builder $query) => $query->orderBy('urutan'))
                    ->preload(),
            ])
            ->recordActions([
                EditAction::make()
                    ->label('Ubah'),
            ])
            ->toolbarActions([
                BulkActionGroup::make([
                    // Terutama untuk mengategorikan produk hasil impor (W03).
                    BulkAction::make('ubahKategori')
                        ->label('Ubah kategori')
                        ->icon(Heroicon::OutlinedTag)
                        ->schema([
                            Select::make('kategori_id')
                                ->label('Kategori baru')
                                ->options(fn () => Kategori::aktif()->orderBy('urutan')->orderBy('nama')->pluck('nama', 'id'))
                                ->searchable()
                                ->required(),
                        ])
                        ->action(function (Collection $records, array $data): void {
                            Produk::whereKey($records->modelKeys())->update(['kategori_id' => $data['kategori_id']]);
                            Notification::make()
                                ->title("Kategori {$records->count()} produk diubah")
                                ->success()
                                ->send();
                        })
                        ->deselectRecordsAfterCompletion(),
                    BulkAction::make('nonaktifkan')
                        ->label('Nonaktifkan')
                        ->icon(Heroicon::OutlinedNoSymbol)
                        ->color('danger')
                        ->requiresConfirmation()
                        ->modalDescription('Produk nonaktif tidak tampil di kasir dan tidak diprediksi, tetapi tetap ada di laporan.')
                        ->action(fn (Collection $records) => Produk::whereKey($records->modelKeys())->update(['aktif' => false]))
                        ->deselectRecordsAfterCompletion(),
                    BulkAction::make('aktifkan')
                        ->label('Aktifkan')
                        ->icon(Heroicon::OutlinedCheckCircle)
                        ->color('success')
                        ->action(fn (Collection $records) => Produk::whereKey($records->modelKeys())->update(['aktif' => true]))
                        ->deselectRecordsAfterCompletion(),
                ]),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ListProduks::route('/'),
            'create' => CreateProduk::route('/buat'),
            'edit' => EditProduk::route('/{record}/ubah'),
        ];
    }
}
