<?php

namespace App\Services;

use App\Enums\JenisPenyesuaian;
use App\Enums\JenisPergerakan;
use App\Exceptions\StokTidakCukup;
use App\Models\PergerakanStok;
use App\Models\Produk;
use Illuminate\Database\Eloquent\ModelNotFoundException;
use Illuminate\Support\Collection;
use Illuminate\Support\Facades\DB;

/**
 * Satu-satunya penulis stok di panel (DESAIN-TEKNIS 6.2).
 *
 * Setiap pemanggilan berjalan dalam satu transaksi basis data:
 * 1. kunci baris produk yang terlibat dengan SELECT ... FOR UPDATE, terurut id
 *    (urutan tetap mencegah deadlock dengan API yang memakai urutan sama);
 * 2. hitung saldo baru dan tolak bila negatif (NFR-07);
 * 3. ubah `produk.stok` dan tambah tepat satu baris `pergerakan_stok` berisi
 *    saldo baru dan nama admin, sehingga saldo terakhir kartu stok selalu
 *    sama dengan stok produk (KS-3).
 *
 * Bila satu baris gagal, seluruh perubahan dalam pemanggilan itu dibatalkan.
 */
class LayananStok
{
    /**
     * @param  list<PerubahanStok>  $perubahan
     * @return Collection<int, PergerakanStok> pergerakan yang tersimpan, urut seperti masukan
     *
     * @throws StokTidakCukup
     * @throws ModelNotFoundException
     */
    public function terapkan(array $perubahan): Collection
    {
        if ($perubahan === []) {
            return collect();
        }

        return DB::transaction(function () use ($perubahan): Collection {
            $ids = collect($perubahan)->pluck('produkId')->unique()->sort()->values();
            $produk = Produk::query()
                ->whereKey($ids)
                ->orderBy('id')
                ->lockForUpdate()
                ->get()
                ->keyBy('id');

            if ($produk->count() !== $ids->count()) {
                throw (new ModelNotFoundException)->setModel(Produk::class, $ids->diff($produk->keys())->all());
            }

            $waktu = now();
            $hasil = collect();
            foreach ($perubahan as $p) {
                $item = $produk[$p->produkId];
                $saldo = $item->stok + $p->jumlah;
                if ($saldo < 0) {
                    throw new StokTidakCukup($item, -$p->jumlah);
                }

                $item->forceFill(['stok' => $saldo])->save();

                $pergerakan = new PergerakanStok;
                $pergerakan->forceFill([
                    'produk_id' => $item->id,
                    'waktu' => $waktu,
                    'jenis' => $p->jenis,
                    'jenis_penyesuaian' => $p->jenisPenyesuaian,
                    'jumlah' => $p->jumlah,
                    'saldo' => $saldo,
                    'transaksi_id' => $p->transaksiId,
                    'dicatat_oleh' => mb_substr($p->pencatat, 0, 100),
                    'keterangan' => filled($p->keterangan) ? mb_substr($p->keterangan, 0, 255) : null,
                ])->save();
                $hasil->push($pergerakan);
            }

            return $hasil;
        }, attempts: 3);
    }

    /**
     * Hasil produksi pagi (US-15): semua baris tercatat bersama atau tidak sama sekali.
     *
     * @param  array<int, int>  $jumlahPerProduk  produk_id => jumlah (> 0)
     */
    public function catatProduksi(array $jumlahPerProduk, string $pencatat): Collection
    {
        return $this->terapkan(collect($jumlahPerProduk)
            ->map(fn (int $jumlah, int $produkId) => new PerubahanStok(
                produkId: $produkId,
                jenis: JenisPergerakan::Produksi,
                jumlah: $jumlah,
                pencatat: $pencatat,
            ))
            ->values()
            ->all());
    }

    /**
     * Penyesuaian stok (US-16).
     *
     * @param  int  $jumlah  bertanda: positif hanya untuk koreksi tambah
     */
    public function sesuaikan(
        int $produkId,
        JenisPenyesuaian $jenis,
        int $jumlah,
        string $alasan,
        string $pencatat,
    ): PergerakanStok {
        return $this->terapkan([new PerubahanStok(
            produkId: $produkId,
            jenis: JenisPergerakan::Penyesuaian,
            jumlah: $jumlah,
            pencatat: $pencatat,
            jenisPenyesuaian: $jenis,
            keterangan: $alasan,
        )])->first();
    }

    /**
     * Sisa akhir hari (US-17): dicatat sebagai penyesuaian berjenis sisa.
     * Produk dengan jumlah sisa 0 dilewati.
     *
     * @param  array<int, int>  $sisaPerProduk  produk_id => jumlah sisa (>= 0)
     */
    public function catatSisaAkhirHari(array $sisaPerProduk, string $pencatat): Collection
    {
        return $this->terapkan(collect($sisaPerProduk)
            ->filter(fn (int $jumlah) => $jumlah > 0)
            ->map(fn (int $jumlah, int $produkId) => new PerubahanStok(
                produkId: $produkId,
                jenis: JenisPergerakan::Penyesuaian,
                jumlah: -$jumlah,
                pencatat: $pencatat,
                jenisPenyesuaian: JenisPenyesuaian::Sisa,
                keterangan: 'Sisa akhir hari',
            ))
            ->values()
            ->all());
    }
}
