<?php

namespace Tests\Feature;

use App\Enums\JenisPenyesuaian;
use App\Enums\JenisPergerakan;
use App\Exceptions\StokTidakCukup;
use App\Models\PergerakanStok;
use App\Services\LayananStok;
use App\Services\PerubahanStok;
use Illuminate\Foundation\Testing\DatabaseTransactions;
use InvalidArgumentException;
use PHPUnit\Framework\Attributes\DataProvider;
use Tests\Concerns\MembuatDataUji;
use Tests\TestCase;

/**
 * Skenario aturan stok yang sama dengan backend/tests/test_stok.py
 * (app/layanan/stok.py). Berkasnya ada di tests/Fixtures/skenario-stok.json;
 * bila aturan di panel atau API berubah sendirian, salah satu tes gagal.
 */
class SkenarioStokTest extends TestCase
{
    use DatabaseTransactions;
    use MembuatDataUji;

    /** @return array<string, array{array<string, mixed>}> */
    public static function skenario(): array
    {
        $data = json_decode(file_get_contents(__DIR__.'/../Fixtures/skenario-stok.json'), true, flags: JSON_THROW_ON_ERROR);

        return collect($data['skenario'])->mapWithKeys(fn (array $s) => [$s['nama'] => [$s]])->all();
    }

    /** @param  array<string, mixed>  $skenario */
    #[DataProvider('skenario')]
    public function test_skenario_bersama_dengan_api(array $skenario): void
    {
        $hasil = $skenario['hasil'];

        if (($hasil['galat'] ?? null) === 'tidak_valid') {
            $this->expectException(InvalidArgumentException::class);
            $this->perubahan($skenario['perubahan'][0], []);

            return;
        }

        $produk = collect($skenario['stok_awal'])->map(fn (int $awal) => $this->buatProduk(stok: $awal));
        $ids = $produk->map->id->all();
        $barisAwal = $produk->map(fn ($p) => $p->pergerakanStok()->count());
        $perubahan = array_map(fn (array $d) => $this->perubahan($d, $ids), $skenario['perubahan']);

        if (($hasil['galat'] ?? null) === 'stok_tidak_cukup') {
            try {
                app(LayananStok::class)->terapkan($perubahan);
                $this->fail('Perubahan seharusnya ditolak karena stok tidak cukup');
            } catch (StokTidakCukup $e) {
                $this->assertSame($ids[$hasil['produk']], $e->produk->id);
                $this->assertSame($hasil['stok_tersisa'], $e->produk->stok);
                $this->assertSame($hasil['diminta'], $e->diminta);
            }
        } else {
            app(LayananStok::class)->terapkan($perubahan);
        }

        foreach ($produk as $kode => $p) {
            $this->assertSame($hasil['stok'][$kode], $p->fresh()->stok, "Stok produk {$kode}");
            $saldo = PergerakanStok::where('produk_id', $p->id)->orderBy('id')->pluck('saldo')->all();
            $this->assertSame($hasil['saldo'][$kode] ?? [], array_slice($saldo, $barisAwal[$kode]), "Saldo produk {$kode}");
            $this->assertSame($hasil['stok'][$kode], end($saldo) ?: 0, "KS-3 produk {$kode}");
        }
    }

    /**
     * @param  array<string, mixed>  $d
     * @param  array<string, int>  $ids
     */
    private function perubahan(array $d, array $ids): PerubahanStok
    {
        return new PerubahanStok(
            produkId: $ids[$d['produk']] ?? 1,
            jenis: JenisPergerakan::from($d['jenis']),
            jumlah: $d['jumlah'],
            pencatat: 'Admin Uji',
            jenisPenyesuaian: isset($d['jenis_penyesuaian']) ? JenisPenyesuaian::from($d['jenis_penyesuaian']) : null,
            keterangan: $d['keterangan'] ?? null,
        );
    }
}
