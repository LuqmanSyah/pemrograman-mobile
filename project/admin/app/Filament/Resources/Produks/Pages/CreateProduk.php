<?php

namespace App\Filament\Resources\Produks\Pages;

use App\Filament\Resources\Produks\ProdukResource;
use Filament\Resources\Pages\CreateRecord;

/** Produk baru selalu mulai dengan stok 0; stok diisi lewat halaman Produksi. */
class CreateProduk extends CreateRecord
{
    protected static string $resource = ProdukResource::class;

    protected static ?string $title = 'Buat produk';

    protected static bool $canCreateAnother = false;

    protected function getRedirectUrl(): string
    {
        return $this->getResource()::getUrl('index');
    }
}
