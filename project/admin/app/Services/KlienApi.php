<?php

namespace App\Services;

use Illuminate\Http\Client\ConnectionException;
use Illuminate\Http\Client\PendingRequest;
use Illuminate\Http\Client\Response;
use Illuminate\Support\Facades\Http;

/**
 * Klien API internal FastAPI (DESAIN-TEKNIS 2.2, 5.3).
 *
 * Rumus rekomendasi (PRD 5.7), risiko habis (PRD 5.9), dan ringkasan
 * penjualan hanya ditulis sekali di backend. Panel tidak menghitung ulang;
 * ia membaca hasilnya lewat endpoint internal yang memakai resolver yang sama
 * dengan aplikasi, sehingga angkanya selalu sama (UAT-14).
 */
class KlienApi
{
    private function http(): PendingRequest
    {
        $cfg = config('services.pos_api');

        return Http::baseUrl(rtrim((string) $cfg['url'], '/'))
            ->withHeaders(['X-Internal-Token' => (string) $cfg['token']])
            ->acceptJson()
            ->timeout($cfg['timeout']);
    }

    /**
     * Menjalankan query ke /internal/graphql dan mengembalikan isi `data`.
     *
     * @param  array<string, mixed>  $variabel
     * @return array<string, mixed>
     */
    public function graphql(string $query, array $variabel = []): array
    {
        $respons = $this->kirim(fn (PendingRequest $h) => $h->post('/internal/graphql', [
            'query' => $query,
            'variables' => (object) $variabel,
        ]));
        $isi = $respons->json() ?? [];
        if (! $respons->successful() || ! empty($isi['errors']) || ! is_array($isi['data'] ?? null)) {
            $pesan = $isi['errors'][0]['message'] ?? $isi['detail'] ?? "HTTP {$respons->status()}";
            throw new ApiTidakTersedia("Query API gagal: {$pesan}");
        }

        return $isi['data'];
    }

    /**
     * Rekomendasi produksi satu tanggal (GET /internal/rekomendasi), terurut
     * dari jumlah terbesar.
     *
     * @return list<array<string, mixed>>
     */
    public function rekomendasi(string $tanggal): array
    {
        $respons = $this->kirim(fn (PendingRequest $h) => $h->get('/internal/rekomendasi', ['tanggal' => $tanggal]));
        if (! $respons->successful()) {
            throw new ApiTidakTersedia("Rekomendasi gagal dimuat (HTTP {$respons->status()})");
        }

        return $respons->json();
    }

    /**
     * Mengantrekan pelatihan manual (POST /internal/model/latih, US-24 KP 2).
     *
     * @return string label versi yang diantrekan, mis. "v3"
     *
     * @throws PelatihanSedangBerjalan bila sudah ada yang antre atau berjalan (409)
     */
    public function latihUlang(string $dipicuOleh): string
    {
        $respons = $this->kirim(fn (PendingRequest $h) => $h->post('/internal/model/latih', ['dipicu_oleh' => $dipicuOleh]));
        if ($respons->status() === 409) {
            $detail = $respons->json('detail');
            throw new PelatihanSedangBerjalan(
                is_array($detail) ? ($detail['pesan'] ?? 'Pelatihan masih berjalan') : (string) $detail,
                is_array($detail) ? ($detail['model_versi_id'] ?? null) : null,
            );
        }
        if (! $respons->successful()) {
            throw new ApiTidakTersedia("Pelatihan gagal diantrekan (HTTP {$respons->status()})");
        }

        return (string) ($respons->json('versi') ?? 'baru');
    }

    /** @param  callable(PendingRequest): Response  $panggil */
    private function kirim(callable $panggil): Response
    {
        try {
            return $panggil($this->http());
        } catch (ConnectionException $e) {
            throw new ApiTidakTersedia('API tidak terjangkau: '.$e->getMessage(), previous: $e);
        }
    }
}
