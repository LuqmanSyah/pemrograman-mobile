"""Penyimpanan bersama foto produk (US-05 KP 5, DESAIN-TEKNIS 2.2).

Panel menyimpan foto di disk public Laravel; folder itu di-mount read-only ke
container API dan disajikan di /media. Di tes, folder diganti tmp_path.
"""

import pytest

from app.main import app

WEBP_KECIL = b"RIFF\x1a\x00\x00\x00WEBPVP8L\x0d\x00\x00\x00/\x00\x00\x00\x10\x07\x10\x11\x11\x88\x88\xfe\x07\x00"


@pytest.fixture
def folder_media(tmp_path, monkeypatch):
    media = next(r for r in app.routes if getattr(r, "name", None) == "media")
    # StaticFiles menyimpan daftar folder saat dibuat, jadi keduanya diganti.
    monkeypatch.setattr(media.app, "directory", str(tmp_path))
    monkeypatch.setattr(media.app, "all_directories", [str(tmp_path)])
    (tmp_path / "produk").mkdir()
    return tmp_path


def test_foto_produk_disajikan_dari_path_relatif(client, folder_media):
    # produk.foto berisi "produk/<nama>.webp"; URL-nya /media/produk/<nama>.webp.
    (folder_media / "produk" / "01jf3abc.webp").write_bytes(WEBP_KECIL)

    res = client.get("/media/produk/01jf3abc.webp")

    assert res.status_code == 200
    assert res.headers["content-type"] == "image/webp"
    assert res.content == WEBP_KECIL


def test_foto_yang_tidak_ada_dibalas_404(client, folder_media):
    assert client.get("/media/produk/tidak-ada.webp").status_code == 404


def test_tidak_bisa_keluar_dari_folder_media(client, folder_media):
    (folder_media.parent / "rahasia.txt").write_text("rahasia")

    res = client.get("/media/../rahasia.txt")
    assert res.status_code == 404
    res = client.get("/media/%2e%2e/rahasia.txt")
    assert res.status_code == 404
