<?php

namespace App\Filament\Widgets;

use App\Services\DataDashboard;
use App\Support\Rupiah;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Table;
use Filament\Widgets\TableWidget;

/** Lima produk terlaris hari ini menurut unit (US-26 KP 3). */
class ProdukTerlaris extends TableWidget
{
    protected static ?bool $isLazyLoaded = false;

    protected static bool $isDiscovered = false;

    protected int|string|array $columnSpan = ['md' => 2];

    public function table(Table $table): Table
    {
        $dashboard = app(DataDashboard::class);

        return $table
            ->heading('Produk terlaris hari ini')
            ->records(fn (): array => collect($dashboard->data()['produkTerlaris'] ?? [])
                ->mapWithKeys(fn (array $p): array => [$p['produk']['id'] => [
                    'nama' => $p['produk']['nama'],
                    'unit' => $p['unit'],
                    'omzet' => $p['omzet'],
                ]])->all())
            ->columns([
                TextColumn::make('nama')->label('Produk'),
                TextColumn::make('unit')->label('Unit')->numeric()->alignEnd(),
                TextColumn::make('omzet')->label('Omzet')->formatStateUsing(fn ($state) => Rupiah::format($state))->alignEnd(),
            ])
            ->paginated(false)
            ->emptyStateHeading($dashboard->galat() ?? 'Belum ada penjualan hari ini')
            ->emptyStateIcon(null);
    }
}
