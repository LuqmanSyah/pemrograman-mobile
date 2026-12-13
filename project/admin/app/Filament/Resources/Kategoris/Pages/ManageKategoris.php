<?php

namespace App\Filament\Resources\Kategoris\Pages;

use App\Filament\Resources\Kategoris\KategoriResource;
use App\Models\Kategori;
use Filament\Actions\CreateAction;
use Filament\Resources\Pages\ManageRecords;

class ManageKategoris extends ManageRecords
{
    protected static string $resource = KategoriResource::class;

    protected function getHeaderActions(): array
    {
        return [
            CreateAction::make()
                ->label('Buat kategori')
                ->modalHeading('Buat kategori')
                // Kategori baru ditaruh paling akhir, sebelum kategori berurutan 999
                // ("Belum dikategorikan" dari impor).
                ->mutateDataUsing(function (array $data): array {
                    $data['urutan'] = (int) Kategori::where('urutan', '<', 999)->max('urutan') + 1;

                    return $data;
                }),
        ];
    }
}
