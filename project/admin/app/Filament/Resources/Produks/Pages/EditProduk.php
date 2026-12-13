<?php

namespace App\Filament\Resources\Produks\Pages;

use App\Filament\Resources\Produks\ProdukResource;
use App\Models\Produk;
use Filament\Actions\Action;
use Filament\Actions\DeleteAction;
use Filament\Resources\Pages\EditRecord;

class EditProduk extends EditRecord
{
    protected static string $resource = ProdukResource::class;

    protected static ?string $title = 'Ubah produk';

    protected function getHeaderActions(): array
    {
        return [
            // Produk yang pernah terjual atau punya kartu stok hanya bisa dinonaktifkan (US-05 KP 4).
            DeleteAction::make()
                ->visible(fn (Produk $record): bool => $record->bisaDihapus()),
        ];
    }

    protected function getSaveFormAction(): Action
    {
        return parent::getSaveFormAction()->label('Simpan perubahan');
    }

    protected function getRedirectUrl(): ?string
    {
        return $this->getResource()::getUrl('index');
    }
}
