<?php

namespace App\Filament\Widgets;

use App\Services\DataDashboard;
use App\Support\Angka;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Table;
use Filament\Widgets\TableWidget;

/**
 * Produk berisiko habis sebelum tutup (US-22 KP 3, US-26 KP 5): stok saat
 * ini lebih kecil daripada perkiraan sisa permintaan hari ini (PRD 5.9).
 */
class ProdukBerisikoHabis extends TableWidget
{
    protected static ?bool $isLazyLoaded = false;

    protected static bool $isDiscovered = false;

    protected int|string|array $columnSpan = 1;

    public function table(Table $table): Table
    {
        $dashboard = app(DataDashboard::class);

        return $table
            ->heading('Produk berisiko habis')
            ->description('Stok saat ini dibanding perkiraan terjual sampai tutup, dihitung saat halaman dibuka (PRD 5.9).')
            ->records(fn (): array => collect($dashboard->data()['berisikoHabis'] ?? [])
                ->mapWithKeys(fn (array $r): array => [$r['produk']['id'] => [
                    'nama' => $r['produk']['nama'],
                    'stok' => $r['stok'],
                    'perkiraan' => $r['perkiraanTerjual'],
                    'selisih' => $r['selisih'],
                ]])->all())
            ->columns([
                TextColumn::make('nama')->label('Produk')->wrap(),
                TextColumn::make('stok')->label('Stok')->numeric()->alignEnd(),
                TextColumn::make('perkiraan')->label('Perkiraan')->numeric()->alignEnd(),
                TextColumn::make('selisih')->label('Selisih')
                    ->formatStateUsing(fn ($state) => Angka::bertanda((float) $state, 0))
                    ->weight('bold')->color('danger')->alignEnd(),
            ])
            ->paginated(false)
            ->emptyStateHeading($dashboard->galat() ?? 'Tidak ada produk berisiko habis')
            ->emptyStateIcon(null);
    }
}
