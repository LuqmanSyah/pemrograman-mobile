class TidakDitemukan(Exception):
    """Data tidak ada atau milik pengguna lain. REST: 404."""


class InputTidakValid(Exception):
    """Input lolos validasi tipe, tetapi melanggar aturan (misalnya rentang tanggal). REST: 400."""
