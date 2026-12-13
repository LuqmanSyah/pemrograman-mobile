<?php

namespace App\Filament\Resources\Kategoris;

use App\Filament\Resources\Kategoris\Pages\ManageKategoris;
use App\Models\Kategori;
use BackedEnum;
use Filament\Actions\DeleteAction;
use Filament\Actions\EditAction;
use Filament\Forms\Components\TextInput;
use Filament\Forms\Components\Toggle;
use Filament\Resources\Resource;
use Filament\Schemas\Schema;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Columns\ToggleColumn;
use Filament\Tables\Table;
use UnitEnum;

/**
 * Kategori produk (US-04, wireframe W05). Urutan diatur dengan menyeret baris
 * (tombol "Ubah urutan"); kategori yang masih dipakai produk tidak bisa dihapus.
 */
class KategoriResource extends Resource
{
    protected static ?string $model = Kategori::class;

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedTag;

    protected static string|UnitEnum|null $navigationGroup = 'Master data';

    protected static ?string $navigationLabel = 'Kategori';

    protected static ?int $navigationSort = 2;

    protected static ?string $modelLabel = 'kategori';

    protected static ?string $pluralModelLabel = 'Kategori';

    protected static ?string $slug = 'kategori';

    protected static ?string $recordTitleAttribute = 'nama';

    public static function form(Schema $schema): Schema
    {
        return $schema
            ->components([
                TextInput::make('nama')
                    ->required()
                    ->maxLength(50)
                    ->unique(ignoreRecord: true),
                Toggle::make('aktif')
                    ->default(true)
                    ->helperText('Kategori nonaktif dan produknya tidak tampil di aplikasi kasir.'),
            ])
            ->columns(1);
    }

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('urutan')
            ->reorderable('urutan')
            ->reorderRecordsTriggerAction(
                fn ($action, bool $isReordering) => $action
                    ->button()
                    ->label($isReordering ? 'Selesai mengurutkan' : 'Ubah urutan'),
            )
            ->paginated(false)
            ->columns([
                TextColumn::make('nama')
                    ->searchable(),
                TextColumn::make('produk_count')
                    ->label('Jumlah produk')
                    ->counts('produk')
                    ->numeric(thousandsSeparator: '.')
                    ->alignEnd(),
                ToggleColumn::make('aktif'),
            ])
            ->recordActions([
                EditAction::make()
                    ->label('Ubah'),
                DeleteAction::make()
                    ->visible(fn (Kategori $record): bool => $record->bisaDihapus()),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ManageKategoris::route('/'),
        ];
    }
}
