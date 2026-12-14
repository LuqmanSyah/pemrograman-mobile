<?php

namespace App\Filament\Pages;

use App\Models\Pengaturan;
use App\Services\ApiTidakTersedia;
use App\Services\KlienApi;
use App\Support\Angka;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\Slider;
use Filament\Forms\Components\ToggleButtons;
use Filament\Notifications\Notification;
use Filament\Pages\Page;
use Filament\Schemas\Components\Actions;
use Filament\Schemas\Components\EmbeddedSchema;
use Filament\Schemas\Components\Form;
use Filament\Schemas\Components\Grid;
use Filament\Schemas\Components\Section;
use Filament\Schemas\Components\Text;
use Filament\Schemas\Components\Utilities\Get;
use Filament\Schemas\Schema;
use Filament\Support\Icons\Heroicon;
use UnitEnum;

/**
 * Pengaturan (US-25, wireframe W18): faktor pengaman k, jam pelatihan
 * harian, dan hari tutup mingguan, disimpan ke baris pengaturan id = 1.
 *
 * API dan worker membaca nilainya setiap kali dipakai: k dan hari tutup
 * langsung berlaku pada rekomendasi (US-25 KP 2), jam pelatihan dipakai
 * worker pada pemeriksaan jadwal berikutnya.
 */
class PengaturanPrediksi extends Page
{
    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedAdjustmentsHorizontal;

    protected static string|UnitEnum|null $navigationGroup = 'Prediksi';

    protected static ?int $navigationSort = 3;

    protected static ?string $title = 'Pengaturan';

    protected static ?string $slug = 'pengaturan';

    public const HARI = [1 => 'Sen', 2 => 'Sel', 3 => 'Rab', 4 => 'Kam', 5 => 'Jum', 6 => 'Sab', 7 => 'Min'];

    /** @var array<string, mixed>|null */
    public ?array $data = [];

    /** Contoh untuk panel Catatan: produk dengan prediksi terbesar besok. */
    public ?array $contoh = null;

    public function getSubheading(): string
    {
        return 'Parameter prediksi dan jadwal';
    }

    public function mount(): void
    {
        $p = Pengaturan::satu();
        $this->form->fill([
            'faktor_pengaman' => (float) $p->faktor_pengaman,
            'jam_pelatihan' => substr((string) $p->jam_pelatihan, 0, 5),
            'hari_tutup' => array_map('strval', $p->hari_tutup ?? []),
        ]);
        $this->contoh = $this->ambilContoh();
    }

    public function form(Schema $schema): Schema
    {
        return $schema
            ->statePath('data')
            ->components([
                Slider::make('faktor_pengaman')
                    ->label('Faktor pengaman (k)')
                    ->range(0, 2)
                    ->step(0.05)
                    ->decimalPlaces(2)
                    ->tooltips()
                    ->pips(density: 25)
                    ->required()
                    ->live()
                    ->hint(fn (Get $get): string => 'k = '.Angka::desimal((float) $get('faktor_pengaman'), 2))
                    ->helperText('Rentang 0–2. Makin besar, makin jarang produk habis tetapi makin banyak sisa. Berlaku langsung tanpa melatih ulang.'),
                Select::make('jam_pelatihan')
                    ->label('Jam pelatihan harian')
                    ->options(collect(range(0, 23))->mapWithKeys(fn (int $j): array => [sprintf('%02d:00', $j) => sprintf('%02d.00 WIB', $j)]))
                    ->required()
                    ->selectablePlaceholder(false)
                    ->native(false)
                    ->extraAttributes(['style' => 'max-width: 16rem']),
                ToggleButtons::make('hari_tutup')
                    ->label('Hari tutup mingguan')
                    ->options(self::HARI)
                    ->multiple()
                    ->inline()
                    ->helperText('Hari tutup tidak diprediksi dan tidak mendapat rekomendasi produksi, langsung setelah disimpan. Data latih tidak berubah: hari tanpa transaksi sudah dianggap tutup.'),
            ]);
    }

    public function content(Schema $schema): Schema
    {
        return $schema->components([
            Grid::make(['lg' => 3])->schema([
                Section::make('Prediksi')
                    ->columnSpan(['lg' => 2])
                    ->schema([
                        Form::make([EmbeddedSchema::make('form')])
                            ->id('form')
                            ->livewireSubmitHandler('simpan')
                            ->footer([Actions::make([Action::make('simpan')->label('Simpan')->submit('simpan')])]),
                    ]),
                Section::make('Catatan')
                    ->columnSpan(['lg' => 1])
                    ->schema(fn (): array => $this->catatan()),
            ]),
        ]);
    }

    public function simpan(): void
    {
        $data = $this->form->getState();
        $k = round((float) $data['faktor_pengaman'], 2);
        abort_unless($k >= 0 && $k <= 2, 422);

        Pengaturan::satu()->update([
            'faktor_pengaman' => $k,
            'jam_pelatihan' => $data['jam_pelatihan'].':00',
            'hari_tutup' => collect($data['hari_tutup'] ?? [])->map(fn ($h) => (int) $h)->sort()->values()->all(),
        ]);

        Notification::make()->title('Pengaturan tersimpan')
            ->body('Faktor pengaman dan hari tutup langsung berlaku pada rekomendasi. Jam pelatihan dipakai worker mulai jadwal berikutnya.')
            ->success()->send();
    }

    /**
     * Ilustrasi pengaruh k untuk satu produk. Jumlah rekomendasi sebenarnya
     * selalu dihitung backend (layanan/rekomendasi.py); di sini hanya
     * kebutuhan ⌈ŷ + k·σ⌉ untuk tiga nilai k sebagai contoh.
     */
    private function catatan(): array
    {
        if (! $this->contoh) {
            return [Text::make('Contoh perhitungan muncul setelah ada prediksi untuk besok.')->color('gray')];
        }
        ['nama' => $nama, 'prediksi' => $y, 'sigma' => $s] = $this->contoh;
        $kini = (float) ($this->data['faktor_pengaman'] ?? 0.5);
        $baris = collect([0, 0.5, 1, $kini])->unique()->sort()->map(
            fn (float $k): Text => Text::make('• k = '.Angka::desimal($k, 2).' → '.(int) ceil(round($y + $k * $s, 9)).' pcs'.($k === $kini ? ' (dipilih)' : ''))
        );

        return [
            Text::make("Contoh untuk {$nama} besok (prediksi ".Angka::desimal($y).', σ '.Angka::desimal($s).'), sebelum dikurangi stok layak jual:'),
            ...$baris->values()->all(),
        ];
    }

    private function ambilContoh(): ?array
    {
        try {
            $baris = collect(app(KlienApi::class)->rekomendasi(today()->addDay()->toDateString()))
                ->sortByDesc('prediksi')->first();
        } catch (ApiTidakTersedia $e) {
            report($e);

            return null;
        }

        return $baris ? ['nama' => $baris['nama'], 'prediksi' => (float) $baris['prediksi'], 'sigma' => (float) $baris['simpangan_galat']] : null;
    }
}
