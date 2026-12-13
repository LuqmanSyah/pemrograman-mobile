-- Data uji UAT-03: penjualan tunai 3 unit CROISSANT oleh kasir Rina.
--
-- Endpoint POST /transaksi baru dibuat di M4, jadi penjualan ditulis langsung
-- dengan urutan yang sama seperti rancangan API (DESAIN-TEKNIS 6.1): kunci
-- baris produk, simpan transaksi dan item, kurangi stok, tambah satu baris
-- kartu stok berjenis penjualan, semuanya dalam satu transaksi basis data.
-- Nomor transaksi berawalan UJI- agar mudah dikenali sebagai data uji.
--
-- Jalankan dari folder project/:
--   docker compose exec -T mysql sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" "$MYSQL_DATABASE"' \
--     < docs/pengujian/m3/jual-tunai-uji.sql
--
-- Bila stok kurang, UPDATE ditolak CHECK (stok >= 0); klien mysql berhenti
-- pada galat pertama dan transaksi yang belum di-commit dibatalkan.

SET @nama_produk = 'CROISSANT';
SET @jumlah = 3;

START TRANSACTION;

SELECT id, harga, stok INTO @produk_id, @harga, @stok
FROM produk WHERE nama = @nama_produk FOR UPDATE;

SELECT id INTO @kasir_id FROM users WHERE email = 'rina@tokorotisenja.id';

INSERT INTO transaksi (nomor, kasir_id, waktu, total, metode, status, uang_diterima, sumber)
VALUES (CONCAT('UJI-', DATE_FORMAT(NOW(), '%Y%m%d%H%i%s')), @kasir_id, NOW(),
        @jumlah * @harga, 'tunai', 'lunas', @jumlah * @harga, 'aplikasi');
SET @transaksi_id = LAST_INSERT_ID();

INSERT INTO transaksi_item (transaksi_id, produk_id, jumlah, harga, subtotal)
VALUES (@transaksi_id, @produk_id, @jumlah, @harga, @jumlah * @harga);

UPDATE produk SET stok = stok - @jumlah WHERE id = @produk_id;

INSERT INTO pergerakan_stok (produk_id, waktu, jenis, jumlah, saldo, transaksi_id)
VALUES (@produk_id, NOW(), 'penjualan', -@jumlah, @stok - @jumlah, @transaksi_id);

COMMIT;

SELECT t.nomor, p.nama, ti.jumlah, p.stok AS stok_sekarang
FROM transaksi t
JOIN transaksi_item ti ON ti.transaksi_id = t.id
JOIN produk p ON p.id = ti.produk_id
WHERE t.id = @transaksi_id;
