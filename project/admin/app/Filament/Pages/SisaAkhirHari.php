<?php

namespace App\Filament\Pages;

use App\Exceptions\StokTidakCukup;
use App\Models\Produk;
use App\Services\LayananStok;
use App\Support\Rupiah;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Facades\Filament;
use Filament\Forms\Components\Hidden;
use Filament\Forms\Components\Repeater;
use Filament\Forms\Components\Repeater\TableColumn;
use Filament\Forms\Components\TextInput;
use Filament\Notifications\Notification;
use Filament\Pages\Page;
use Filament\Schemas\Components\EmbeddedSchema;
use Filament\Schemas\Components\Form;
use Filament\Schemas\Components\Section;
use Filament\Schemas\Components\Text;
use Filament\Schemas\Components\Utilities\Get;
use Filament\Schemas\Schema;
use Filament\Support\Enums\Alignment;
use Filament\Support\Enums\FontWeight;
use Filament\Support\Icons\Heroicon;
use UnitEnum;

/**
 * Sisa akhir hari (US-17, wireframe W09). Menampilkan produk berumur simpan
 * 1 hari yang masih berstok. Jumlah sisa terisi sama dengan stok; admin bisa
 * mengubahnya sesuai hitungan fisik. Sisa dicatat sebagai penyesuaian
 * berjenis "sisa" untuk semua baris sekaligus.
 */
class SisaAkhirHari extends Page
{
    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedMoon;

    protected static string|UnitEnum|null $navigationGroup = 'Stok';

    protected static ?int $navigationSort = 3;

    protected static ?string $title = 'Sisa akhir hari';

    protected static ?string $slug = 'sisa-akhir-hari';

    /** @var array<string, mixed>|null */
    public ?array $data = [];

    public function getSubheading(): string
    {
        return now()->translatedFormat('l, j M Y').' · produk berumur simpan 1 hari yang masih memiliki stok';
    }

    public function mount(): void
    {
        $this->isiUlang();
    }

    /** Isi form dari stok terbaru. Dipanggil saat halaman dibuka dan setelah menyimpan. */
    public function isiUlang(): void
    {
        $this->form->fill([
            'baris' => Produk::query()
                ->where('umur_simpan_hari', 1)
                ->where('stok', '>', 0)
                ->orderBy('nama')
                ->get()
                ->map(fn (Produk $p): array => [
                    'produk_id' => $p->id,
                    'nama' => $p->nama,
                    'stok' => $p->stok,
                    'harga' => $p->harga,
                    'jumlah' => $p->stok,
                ])
                ->all(),
        ]);
    }

    public function form(Schema $schema): Schema
    {
        return $schema
            ->statePath('data')
            ->components([
                Repeater::make('baris')
                    ->hiddenLabel()
                    ->table([
                        TableColumn::make('Produk'),
                        TableColumn::make('Stok sekarang')->alignment(Alignment::End)->width('140px'),
                        TableColumn::make('Jumlah sisa')->alignment(Alignment::End)->width('160px'),
                        TableColumn::make('Harga')->alignment(Alignment::End)->width('140px'),
                        TableColumn::make('Nilai sisa')->alignment(Alignment::End)->width('160px'),
                    ])
                    ->schema([
                        Hidden::make('produk_id'),
                        Text::make(fn (Get $get): string => (string) $get('nama')),
                        Text::make(fn (Get $get): string => number_format((int) $get('stok'), 0, ',', '.'))->extraAttributes(['style' => 'display:block;text-align:end']),
                        TextInput::make('jumlah')
                            ->label('Jumlah sisa')
                            ->integer()
                            ->minValue(0)
                            ->maxValue(fn (Get $get): int => (int) $get('stok'))
                            ->required()
                            ->extraInputAttributes(['style' => 'text-align:end'])
                            ->live(onBlur: true),
                        Text::make(fn (Get $get): string => Rupiah::format((int) $get('harga')))->extraAttributes(['style' => 'display:block;text-align:end']),
                        Text::make(fn (Get $get): string => Rupiah::format((int) $get('jumlah') * (int) $get('harga')))->extraAttributes(['style' => 'display:block;text-align:end']),
                    ])
                    ->addable(false)
                    ->deletable(false)
                    ->reorderable(false),
                Text::make(function (Get $get): string {
                    $baris = collect($get('baris') ?? []);
                    $unit = (int) $baris->sum(fn ($b) => (int) ($b['jumlah'] ?? 0));
                    $nilai = (int) $baris->sum(fn ($b) => (int) ($b['jumlah'] ?? 0) * (int) ($b['harga'] ?? 0));

                    return "Total sisa: {$unit} unit · ".Rupiah::format($nilai);
                })
                    ->weight(FontWeight::SemiBold)
                    ->extraAttributes(['style' => 'display:block;text-align:end'])
                    ->visible(fn (Get $get): bool => filled($get('baris'))),
                Text::make('Jumlah sisa terisi sama dengan stok; ubah bila berbeda dengan hitungan fisik.')
                    ->color('gray')
                    ->size('sm')
                    ->visible(fn (Get $get): bool => filled($get('baris'))),
                Text::make('Tidak ada produk berumur simpan 1 hari yang masih memiliki stok.')
                    ->color('gray')
                    ->visible(fn (Get $get): bool => blank($get('baris'))),
            ]);
    }

    protected function getHeaderActions(): array
    {
        return [
            Action::make('simpan')
                ->label('Simpan sisa')
                ->submit('simpan')
                // Tombol ada di header, di luar elemen <form>.
                ->formId('form-sisa')
                ->disabled(fn (): bool => blank($this->data['baris'] ?? null)),
        ];
    }

    public function content(Schema $schema): Schema
    {
        return $schema->components([
            Section::make()->schema([
                Form::make([EmbeddedSchema::make('form')])
                    ->id('form-sisa')
                    ->livewireSubmitHandler('simpan'),
            ]),
        ]);
    }

    public function simpan(): void
    {
        $data = $this->form->getState();
        $sisa = collect($data['baris'] ?? [])
            ->mapWithKeys(fn (array $b): array => [(int) $b['produk_id'] => (int) $b['jumlah']])
            ->all();

        try {
            $hasil = app(LayananStok::class)->catatSisaAkhirHari($sisa, Filament::auth()->user()->name);
        } catch (StokTidakCukup $e) {
            // Stok berubah setelah halaman dibuka (mis. ada penjualan). Tidak ada yang tersimpan.
            Notification::make()
                ->title('Sisa tidak disimpan')
                ->body($e->getMessage().' Daftar sudah dimuat ulang; periksa lagi lalu simpan.')
                ->danger()
                ->persistent()
                ->send();
            $this->isiUlang();

            return;
        }

        Notification::make()
            ->title('Sisa akhir hari tersimpan')
            ->body($hasil->count().' produk · '.(-$hasil->sum('jumlah')).' unit dicatat sebagai sisa.')
            ->success()
            ->send();

        $this->isiUlang();
    }
}
