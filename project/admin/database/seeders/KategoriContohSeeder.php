<?php

namespace Database\Seeders;

use App\Models\Kategori;
use App\Models\Produk;
use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;

/**
 * Kategori contoh Toko Roti Senja untuk produk hasil impor dataset (M3).
 *
 * Jalankan sekali setelah impor:
 *   docker compose exec admin php artisan db:seed --class=KategoriContohSeeder
 *
 * Tidak dipanggil DatabaseSeeder (yang berjalan setiap container panel mulai).
 * Aman diulang: kategori dibuat bila belum ada, dan hanya produk yang masih
 * berada di "Belum dikategorikan" yang dipindahkan, sehingga pilihan admin
 * tidak pernah ditimpa. Produk yang tidak ada di daftar tetap di "Belum
 * dikategorikan" dan bisa dipindahkan dengan aksi massal "Ubah kategori".
 *
 * Nama produk adalah nama asli di dataset (huruf kapital). Umur simpan hanya
 * diubah untuk kategori yang tidak habis dalam sehari, agar produk itu tidak
 * masuk daftar Sisa akhir hari.
 */
class KategoriContohSeeder extends Seeder
{
    /** nama kategori => [urutan, umur simpan baru atau null, daftar nama produk] */
    private const PEMETAAN = [
        'Roti' => [1, null, [
            'TRADITIONAL BAGUETTE', 'BAGUETTE', 'DEMI BAGUETTE', 'CEREAL BAGUETTE', 'BAGUETTE GRAINE',
            'BAGUETTE APERO', 'COUPE', 'BANETTE', 'BANETTINE', 'PAIN BANETTE', 'FICELLE', 'PAIN',
            'DEMI PAIN', 'PAIN S/SEL', 'PAIN DE MIE', 'PAIN GRAINES', 'PAIN NOIR', 'BOULE 200G',
            'BOULE 400G', 'BOULE POLKA', 'CAMPAGNE', 'COMPLET', 'SEIGLE', 'MOISSON', 'SPECIAL BREAD',
            'SPECIAL BREAD KG', 'VIK BREAD', 'QUIM BREAD', 'DIVERS BOULANGERIE', 'SACHET DE CROUTON',
        ]],
        'Pastri' => [2, null, [
            'CROISSANT', 'CROISSANT AMANDES', 'PAIN AU CHOCOLAT', 'PAIN CHOCO AMANDES', 'PAIN AUX RAISINS',
            'PAIN SUISSE PEPITO', 'CHAUSSON AUX POMMES', 'KOUIGN AMANN', 'GD KOUIGN AMANN', 'BRIOCHE',
            'BRIOCHETTE', 'BRIOCHE DE NOEL', 'VIENNOISE', 'GACHE', 'PALMIER', 'DIVERS VIENNOISERIE',
            'SACHET VIENNOISERIE', 'SACHET DE VIENNOISERIE',
        ]],
        'Kue' => [3, null, [
            'TARTELETTE', 'TARTELETTE FRAISE', 'TARTELETTE CHOC', 'TARTELETTE COCKTAIL', 'ECLAIR',
            'ECLAIR FRAISE PISTACHE', 'FLAN', 'FLAN ABRICOT', 'GRAND FAR BRETON', 'GD FAR BRETON',
            'PARIS BREST', 'MILLES FEUILLES', 'FRAISIER', 'FRAMBOISIER', 'NANTAIS', 'PT NANTAIS',
            'GD NANTAIS', 'TROPEZIENNE', 'TROPEZIENNE FRAMBOISE', 'SAVARIN', 'NOIX JAPONAISE',
            'FONDANT CHOCOLAT', 'ROYAL', 'ROYAL 4P', 'ROYAL 6P', 'CHOU CHANTILLY', 'RELIGIEUSE',
            'ST HONORE', 'ENTREMETS', 'TARTE FRUITS 4P', 'TARTE FRUITS 6P', 'TARTE FRAISE 4PER',
            'TARTE FRAISE 6P', 'TARTE FINE', 'PLAQUE TARTE 25P', 'GAL FRANGIPANE 4P', 'GAL FRANGIPANE 6P',
            'GAL POMME 4P', 'GAL POMME 6P', 'GAL POIRE CHOCO 4P', 'GAL POIRE CHOCO 6P', 'GALETTE 8 PERS',
            'BUCHE 4PERS', 'BUCHE 6PERS', 'BUCHE 8PERS', 'DELICETROPICAL', 'BROWNIES', 'NID DE POULE',
            'CRUMBLE', 'CRUMBLECARAMEL OU PISTAE', 'TULIPE', 'CAKE', 'DOUCEUR D HIVER', 'TROIS CHOCOLAT',
            'ARMORICAIN', 'GUERANDAIS', 'DIVERS PATISSERIE',
        ]],
        'Kue kering dan permen' => [4, 5, [
            'COOKIE', 'MACARON', '12 MACARON', 'FINANCIER', 'FINANCIER X5', 'PALET BRETON', 'SABLE F  P',
            'MERINGUE', 'CARAMEL NOIX', 'BOTTEREAU', 'PAILLE', 'SUCETTE', 'GRANDE SUCETTE',
            'REDUCTION SUCREES 12', 'REDUCTION SUCREES 24', 'DIVERS CONFISERIE',
        ]],
        'Sandwich dan hidangan' => [5, null, [
            'FORMULE SANDWICH', 'SANDWICH COMPLET', 'SAND JB', 'SAND JB EMMENTAL', 'DIVERS SANDWICHS',
            'TRAITEUR', 'PLAT', 'PLAT 6.50E', 'PLAT 7.00', 'PLAT 7.60E', 'PLAT 8.30E', 'PLATPREPARE5,50',
            'PLATPREPARE6,00', 'PLATPREPARE6,50', 'PLATPREPARE7,00', 'FORMULE PLAT PREPARE',
            'FORMULE PATE', 'PATES', 'PT PLATEAU SALE', 'GD PLATEAU SALE',
        ]],
        'Minuman' => [6, 30, [
            'CAFE OU EAU', 'BOISSON 33CL', 'THE', 'CHOCOLAT', 'DIVERS BOISSONS',
        ]],
    ];

    public function run(): void
    {
        DB::transaction(function (): void {
            $belum = Kategori::where('nama', Kategori::BELUM_DIKATEGORIKAN)->first();
            $dipindah = 0;

            foreach (self::PEMETAAN as $nama => [$urutan, $umurSimpan, $namaProduk]) {
                $kategori = Kategori::firstOrCreate(['nama' => $nama], ['urutan' => $urutan, 'aktif' => true]);
                if (! $belum) {
                    continue;
                }

                $produk = Produk::where('kategori_id', $belum->id)->whereIn('nama', $namaProduk);
                $perubahan = ['kategori_id' => $kategori->id];
                if ($umurSimpan !== null) {
                    $perubahan['umur_simpan_hari'] = $umurSimpan;
                }
                $dipindah += $produk->update($perubahan);
            }

            $sisa = $belum ? Produk::where('kategori_id', $belum->id)->count() : 0;
            $this->command?->info("{$dipindah} produk dikategorikan; {$sisa} produk masih \"".Kategori::BELUM_DIKATEGORIKAN.'".');
        });
    }
}
