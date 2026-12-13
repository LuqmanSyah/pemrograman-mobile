"""Katalog dan stok untuk aplikasi (US-06, US-19, DESAIN-TEKNIS 5.2.2)."""

from app.models import Kategori, Produk

from .conftest import bearer


def test_kategori_aktif_terurut(client, kasir, buat_sesi):
    with buat_sesi() as db:
        db.add_all(
            [
                Kategori(nama="Pastri", urutan=2),
                Kategori(nama="Roti", urutan=1),
                Kategori(nama="Arsip", urutan=0, aktif=False),
                Kategori(nama="Belum dikategorikan", urutan=999),
            ]
        )
        db.commit()

    res = client.get("/kategori", headers=kasir["header"])

    assert res.status_code == 200
    assert [k["nama"] for k in res.json()] == ["Roti", "Pastri", "Belum dikategorikan"]
    assert set(res.json()[0]) == {"id", "nama", "urutan"}


def test_produk_aktif_dengan_stok_dan_foto_url(client, kasir, buat_produk):
    buat_produk("Croissant", harga=15500, stok=12, foto="produk/3f2a.webp")
    buat_produk("Baguette", harga=17000)

    res = client.get("/produk", headers=kasir["header"])

    assert res.status_code == 200
    data = res.json()
    assert [p["nama"] for p in data] == ["Baguette", "Croissant"]
    croissant = data[1]
    assert croissant["harga"] == 15500
    assert croissant["stok"] == 12
    # URL lengkap dari alamat yang dipakai klien + /media/<produk.foto>.
    assert croissant["foto_url"] == "http://testserver/media/produk/3f2a.webp"
    # Produk tanpa foto: aplikasi menampilkan gambar pengganti.
    assert data[0]["foto_url"] is None
    assert data[0]["stok"] == 0


def test_foto_url_mengikuti_host_klien(client, kasir, buat_produk):
    # Emulator memanggil 10.0.2.2:8000, ponsel memanggil IP laptop.
    buat_produk("Croissant", foto="produk/a.jpg")
    res = client.get("/produk", headers={**kasir["header"], "host": "10.0.2.2:8000"})
    assert res.json()[0]["foto_url"] == "http://10.0.2.2:8000/media/produk/a.jpg"


def test_produk_nonaktif_dan_kategori_nonaktif_tidak_tampil(client, kasir, buat_produk):
    # US-05 KP 2 dan UAT-02: produk nonaktif hilang dari katalog.
    buat_produk("Croissant")
    buat_produk("Banette Lama", aktif=False)
    buat_produk("Kopi", kategori="Minuman", kategori_aktif=False)

    res = client.get("/produk", headers=kasir["header"])

    assert [p["nama"] for p in res.json()] == ["Croissant"]


def test_perubahan_dari_panel_langsung_terlihat(client, kasir, buat_produk, buat_sesi):
    # UAT-02: admin mengubah harga dan menonaktifkan produk, kasir memuat ulang.
    croissant = buat_produk("Croissant", harga=15000)
    banette = buat_produk("Banette")
    with buat_sesi() as db:
        db.get(Produk, croissant.id).harga = 16500
        db.get(Produk, banette.id).aktif = False
        db.commit()

    data = client.get("/produk", headers=kasir["header"]).json()

    assert data == [
        {
            "id": croissant.id,
            "nama": "Croissant",
            "kategori_id": croissant.kategori_id,
            "harga": 16500,
            "stok": 0,
            "foto_url": None,
        }
    ]


def test_cari_nama_dan_filter_kategori(client, kasir, buat_produk):
    buat_produk("CROISSANT", kategori="Pastri")
    buat_produk("Croissant Amande", kategori="Pastri")
    buat_produk("Baguette", kategori="Roti")
    roti_id = buat_produk("Pain de Mie", kategori="Roti").kategori_id

    def nama(params):
        return [p["nama"] for p in client.get("/produk", params=params, headers=kasir["header"]).json()]

    assert nama({"q": "crois"}) == ["CROISSANT", "Croissant Amande"]
    assert nama({"q": "  amande "}) == ["Croissant Amande"]
    assert nama({"kategori_id": roti_id}) == ["Baguette", "Pain de Mie"]
    assert nama({"q": "pain", "kategori_id": roti_id}) == ["Pain de Mie"]
    # Karakter khusus LIKE dibaca apa adanya.
    assert nama({"q": "%"}) == []
    assert nama({"q": "_"}) == []


def test_stok_terkecil_dulu_dengan_nama_kategori(client, pemilik, buat_produk):
    buat_produk("Croissant", stok=24, kategori="Pastri")
    buat_produk("Banette", stok=0, kategori="Roti")
    buat_produk("Boule", stok=9, kategori="Roti")
    buat_produk("Arsip", stok=1, aktif=False)

    res = client.get("/stok", headers=pemilik["header"])

    assert res.status_code == 200
    assert [(p["nama"], p["kategori"], p["stok"]) for p in res.json()] == [
        ("Banette", "Roti", 0),
        ("Boule", "Roti", 9),
        ("Croissant", "Pastri", 24),
    ]


def test_katalog_butuh_login(client):
    for path in ("/kategori", "/produk", "/stok"):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=bearer("palsu")).status_code == 401
