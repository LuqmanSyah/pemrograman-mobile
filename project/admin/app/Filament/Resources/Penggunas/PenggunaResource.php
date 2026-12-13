<?php

namespace App\Filament\Resources\Penggunas;

use App\Enums\Peran;
use App\Filament\Resources\Penggunas\Pages\ManagePenggunas;
use App\Models\Pengguna;
use BackedEnum;
use Filament\Actions\Action;
use Filament\Actions\ActionGroup;
use Filament\Actions\DeleteAction;
use Filament\Actions\EditAction;
use Filament\Forms\Components\Select;
use Filament\Forms\Components\TextInput;
use Filament\Forms\Components\Toggle;
use Filament\Notifications\Notification;
use Filament\Resources\Resource;
use Filament\Schemas\Schema;
use Filament\Support\Icons\Heroicon;
use Filament\Tables\Columns\TextColumn;
use Filament\Tables\Filters\TernaryFilter;
use Filament\Tables\Table;
use Illuminate\Validation\Rules\Password;
use UnitEnum;

/**
 * Pengguna aplikasi (US-02, wireframe W06): akun kasir dan pemilik untuk
 * aplikasi Android. Tidak ada pendaftaran mandiri; semua akun dibuat di sini.
 */
class PenggunaResource extends Resource
{
    protected static ?string $model = Pengguna::class;

    protected static string|BackedEnum|null $navigationIcon = Heroicon::OutlinedUsers;

    protected static string|UnitEnum|null $navigationGroup = 'Master data';

    protected static ?string $navigationLabel = 'Pengguna aplikasi';

    protected static ?int $navigationSort = 3;

    protected static ?string $modelLabel = 'akun';

    protected static ?string $pluralModelLabel = 'Pengguna aplikasi';

    protected static ?string $slug = 'pengguna';

    protected static ?string $recordTitleAttribute = 'nama';

    /** Aturan password akun aplikasi, dipakai saat membuat akun dan atur ulang. */
    public static function inputPassword(string $label = 'Password'): TextInput
    {
        return TextInput::make('password')
            ->label($label)
            ->password()
            ->revealable()
            ->required()
            ->maxLength(72)
            ->rule(Password::min(8)->letters()->numbers())
            ->helperText('Minimal 8 karakter, berisi huruf dan angka. Sampaikan ke pemilik akun.');
    }

    public static function form(Schema $schema): Schema
    {
        return $schema
            ->components([
                TextInput::make('nama')
                    ->required()
                    ->maxLength(100),
                TextInput::make('email')
                    ->email()
                    ->required()
                    ->maxLength(150)
                    ->unique(ignoreRecord: true),
                Select::make('peran')
                    ->options(Peran::bisaDipilih())
                    ->required()
                    ->native(false),
                // Password hanya diisi saat membuat akun; setelahnya lewat
                // aksi "Atur ulang password".
                self::inputPassword()
                    ->visibleOn('create'),
                Toggle::make('aktif')
                    ->default(true)
                    ->helperText('Akun nonaktif tidak bisa login dan sesinya langsung ditolak.'),
            ]);
    }

    public static function table(Table $table): Table
    {
        return $table
            ->defaultSort('nama')
            ->columns([
                TextColumn::make('nama')
                    ->searchable()
                    ->sortable(),
                TextColumn::make('email')
                    ->searchable(),
                TextColumn::make('peran')
                    ->badge(),
                TextColumn::make('aktif')
                    ->label('Status')
                    ->badge()
                    ->formatStateUsing(fn (bool $state): string => $state ? 'Aktif' : 'Nonaktif')
                    ->color(fn (bool $state): string => $state ? 'success' : 'gray'),
                TextColumn::make('login_terakhir')
                    ->label('Login terakhir')
                    ->dateTime('j M Y, H.i')
                    ->placeholder('–')
                    ->sortable(),
                TextColumn::make('created_at')
                    ->label('Dibuat')
                    ->dateTime('j M Y, H.i')
                    ->sortable()
                    ->toggleable(isToggledHiddenByDefault: true),
            ])
            ->filters([
                TernaryFilter::make('aktif')
                    ->label('Status')
                    ->trueLabel('Aktif')
                    ->falseLabel('Nonaktif'),
            ])
            ->recordActions([
                EditAction::make()
                    ->label('Ubah')
                    ->hidden(fn (Pengguna $record): bool => $record->isSistem()),
                ActionGroup::make([
                    Action::make('aturUlangPassword')
                        ->label('Atur ulang password')
                        ->icon(Heroicon::OutlinedKey)
                        ->modalHeading(fn (Pengguna $record): string => "Atur ulang password {$record->nama}")
                        ->schema([self::inputPassword('Password baru')])
                        ->action(function (Pengguna $record, array $data): void {
                            $record->update(['password' => $data['password']]);
                            Notification::make()->title('Password diperbarui')->success()->send();
                        }),
                    Action::make('nonaktifkan')
                        ->label('Nonaktifkan')
                        ->icon(Heroicon::OutlinedNoSymbol)
                        ->color('danger')
                        ->requiresConfirmation()
                        ->modalDescription('Akun tidak bisa login, dan sesi yang sedang berjalan langsung ditolak.')
                        ->visible(fn (Pengguna $record): bool => $record->aktif)
                        ->action(fn (Pengguna $record) => $record->update(['aktif' => false])),
                    Action::make('aktifkan')
                        ->label('Aktifkan')
                        ->icon(Heroicon::OutlinedCheckCircle)
                        ->color('success')
                        ->visible(fn (Pengguna $record): bool => ! $record->aktif)
                        ->action(fn (Pengguna $record) => $record->update(['aktif' => true])),
                    DeleteAction::make()
                        ->visible(fn (Pengguna $record): bool => $record->bisaDihapus()),
                ])
                    // Akun sistem (Data Historis) tidak bisa diubah sama sekali.
                    ->hidden(fn (Pengguna $record): bool => $record->isSistem()),
            ]);
    }

    public static function getPages(): array
    {
        return [
            'index' => ManagePenggunas::route('/'),
        ];
    }
}
