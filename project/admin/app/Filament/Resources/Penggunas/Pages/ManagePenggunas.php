<?php

namespace App\Filament\Resources\Penggunas\Pages;

use App\Enums\Peran;
use App\Filament\Resources\Penggunas\PenggunaResource;
use Filament\Actions\CreateAction;
use Filament\Resources\Pages\ManageRecords;
use Filament\Schemas\Components\Tabs\Tab;
use Illuminate\Database\Eloquent\Builder;

class ManagePenggunas extends ManageRecords
{
    protected static string $resource = PenggunaResource::class;

    protected function getHeaderActions(): array
    {
        return [
            CreateAction::make()->label('Buat akun'),
        ];
    }

    public function getTabs(): array
    {
        return [
            'semua' => Tab::make('Semua'),
            'kasir' => Tab::make('Kasir')
                ->modifyQueryUsing(fn (Builder $query) => $query->where('peran', Peran::Kasir)),
            'pemilik' => Tab::make('Pemilik')
                ->modifyQueryUsing(fn (Builder $query) => $query->where('peran', Peran::Pemilik)),
        ];
    }
}
