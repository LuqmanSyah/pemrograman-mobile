<?php

namespace App\Filament\Resources\PenyesuaianStoks\Pages;

use App\Enums\JenisPenyesuaian;
use App\Exceptions\StokTidakCukup;
use App\Filament\Resources\PenyesuaianStoks\PenyesuaianStokResource;
use App\Services\LayananStok;
use Filament\Actions\Action;
use Filament\Facades\Filament;
use Filament\Notifications\Notification;
use Filament\Resources\Pages\ManageRecords;
use Filament\Schemas\Components\Tabs\Tab;
use Illuminate\Database\Eloquent\Builder;

class ManagePenyesuaianStoks extends ManageRecords
{
    protected static string $resource = PenyesuaianStokResource::class;

    protected static ?string $title = 'Penyesuaian stok';

    protected function getHeaderActions(): array
    {
        return [
            Action::make('buatPenyesuaian')
                ->label('Buat penyesuaian')
                ->modalHeading('Buat penyesuaian stok')
                ->modalSubmitActionLabel('Simpan')
                ->modalWidth('xl')
                ->schema(PenyesuaianStokResource::formPenyesuaian())
                ->action(function (array $data, Action $action): void {
                    [$jenis, $jumlah] = PenyesuaianStokResource::terjemahkanJenis($data['jenis'], (int) $data['jumlah']);
                    try {
                        $baris = app(LayananStok::class)->sesuaikan(
                            (int) $data['produk_id'],
                            $jenis,
                            $jumlah,
                            trim($data['alasan']),
                            Filament::auth()->user()->name,
                        );
                    } catch (StokTidakCukup $e) {
                        // Stok berubah sejak form dibuka (mis. ada penjualan): modal tetap terbuka.
                        Notification::make()->title('Penyesuaian ditolak')->body($e->getMessage())->danger()->send();
                        $action->halt();
                    }

                    Notification::make()
                        ->title('Penyesuaian tersimpan')
                        ->body("Stok {$baris->produk->nama} sekarang {$baris->saldo}.")
                        ->success()
                        ->send();
                }),
        ];
    }

    public function getTabs(): array
    {
        $tab = fn (string $label, JenisPenyesuaian $jenis): Tab => Tab::make($label)
            ->modifyQueryUsing(fn (Builder $query) => $query->where('jenis_penyesuaian', $jenis));

        return [
            'semua' => Tab::make('Semua'),
            'sisa' => $tab('Sisa', JenisPenyesuaian::Sisa),
            'rusak' => $tab('Rusak', JenisPenyesuaian::Rusak),
            'koreksi' => $tab('Koreksi', JenisPenyesuaian::Koreksi),
        ];
    }
}
