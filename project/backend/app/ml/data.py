"""Mengambil data latih dari database (PRD 5.1).

Hanya transaksi berstatus `lunas` yang dihitung, termasuk hasil impor.
Tanggal diambil dari `transaksi.waktu`, yang sudah berisi waktu WIB.
"""

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.engine import Connection, Engine

from ..models import Pengaturan, Produk, StatusTransaksi, Transaksi, TransaksiItem


def muat_penjualan(bind: Engine | Connection) -> pd.DataFrame:
    """Unit terjual per produk per tanggal: kolom tanggal, produk_id, jumlah."""
    tanggal = func.date(Transaksi.waktu).label("tanggal")
    q = (
        select(tanggal, TransaksiItem.produk_id, func.sum(TransaksiItem.jumlah).label("jumlah"))
        .join(TransaksiItem, TransaksiItem.transaksi_id == Transaksi.id)
        .where(Transaksi.status == StatusTransaksi.lunas)
        .group_by(tanggal, TransaksiItem.produk_id)
    )
    with _koneksi(bind) as conn:
        df = pd.DataFrame(conn.execute(q).all(), columns=["tanggal", "produk_id", "jumlah"])
    df["tanggal"] = pd.to_datetime(df["tanggal"])
    df["produk_id"] = df["produk_id"].astype(int)
    df["jumlah"] = df["jumlah"].astype(float)
    return df


def muat_produk(bind: Engine | Connection) -> pd.DataFrame:
    """Info produk, indeks produk_id: nama, kategori_id, harga, umur_simpan_hari, aktif."""
    q = select(
        Produk.id, Produk.nama, Produk.kategori_id, Produk.harga, Produk.umur_simpan_hari,
        Produk.aktif,
    )
    with _koneksi(bind) as conn:
        df = pd.DataFrame(
            conn.execute(q).all(),
            columns=["produk_id", "nama", "kategori_id", "harga", "umur_simpan_hari", "aktif"],
        )
    return df.set_index("produk_id").sort_index()


def muat_hari_tutup(bind: Engine | Connection) -> list[int]:
    """Hari tutup mingguan dari pengaturan, nomor hari ISO (1 = Senin)."""
    with _koneksi(bind) as conn:
        nilai = conn.scalar(select(Pengaturan.hari_tutup).where(Pengaturan.id == 1))
    return list(nilai or [])


class _koneksi:
    """Menerima Engine atau Connection; Engine dibuka dan ditutup di sini."""

    def __init__(self, bind):
        self.bind = bind
        self.milik_sendiri = isinstance(bind, Engine)

    def __enter__(self) -> Connection:
        self.conn = self.bind.connect() if self.milik_sendiri else self.bind
        return self.conn

    def __exit__(self, *_):
        if self.milik_sendiri:
            self.conn.close()
