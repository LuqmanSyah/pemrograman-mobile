<?php

namespace App\Services;

/**
 * Data Dashboard panel (US-26) dari satu query GraphQL internal. Disimpan
 * per request (singleton), sehingga semua widget Dashboard yang dirender
 * bersamaan memakai satu hasil yang sama dengan aplikasi (UAT-14).
 */
class DataDashboard
{
    public const QUERY = <<<'GRAPHQL'
        query DashboardPanel {
          dashboard {
            tanggal omzet jumlahTransaksi rataRataTransaksi jumlahNonTunai dataSampai
            pembanding { tanggal omzet jumlahTransaksi rataRataTransaksi }
            omzetHarian(hari: 30) { tanggal omzet jumlahTransaksi }
            produkTerlaris(batas: 5) { produk { id nama } unit omzet }
            metodePembayaran { metode jumlahTransaksi omzet }
            berisikoHabis { produk { id nama } stok prediksiHariIni sisaPermintaan perkiraanTerjual selisih }
          }
        }
        GRAPHQL;

    /** @var array<string, mixed>|null */
    private ?array $data = null;

    private ?string $galat = null;

    public function __construct(private KlienApi $api) {}

    /** @return array<string, mixed>|null null bila API gagal (lihat galat()). */
    public function data(): ?array
    {
        if ($this->data === null && $this->galat === null) {
            try {
                $this->data = $this->api->graphql(self::QUERY)['dashboard'];
            } catch (ApiTidakTersedia $e) {
                report($e);
                $this->galat = 'Data dashboard tidak dapat dimuat dari API. Coba muat ulang halaman.';
            }
        }

        return $this->data;
    }

    public function galat(): ?string
    {
        $this->data();

        return $this->galat;
    }
}
