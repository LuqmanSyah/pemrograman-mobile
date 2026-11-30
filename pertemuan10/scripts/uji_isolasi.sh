#!/usr/bin/env bash
# Bukti isolasi data (tugas pertemuan 10): pengguna A tidak dapat membaca,
# mengubah, maupun menghapus kegiatan milik pengguna B.
#
# Pemakaian (stack Docker Compose sudah berjalan):
#   ./scripts/uji_isolasi.sh                  # http://localhost:8000
#   ./scripts/uji_isolasi.sh http://host:8000
#
# Setiap kali dijalankan, dua akun baru dibuat dengan email unik, jadi skrip
# boleh diulang. Kode keluar 0 bila semua langkah sesuai harapan.
set -euo pipefail

API=${1:-http://localhost:8000}
JSON='Content-Type: application/json'
SUFIKS=$(date +%s)
EMAIL_A="ani.$SUFIKS@contoh.id"
EMAIL_B="budi.$SUFIKS@contoh.id"
PASSWORD=rahasia123
TANGGAL=2026-10-06
GAGAL=0

# Kirim request; cetak badan respons lalu kode status di baris terakhir.
req() { curl -s -w '\n%{http_code}' "$@"; }
kode() { tail -n1 <<<"$1"; }
badan() { sed '$d' <<<"$1"; }
ambil() { sed -nE "s/.*\"$1\":\"?([^\",}]*).*/\1/p" <<<"$2" | head -n1; }

periksa() { # periksa "<siapa> <langkah>" <kode-harapan> <respons> [keterangan]
  local hasil
  hasil=$(kode "$3")
  if [[ $hasil == "$2" ]]; then
    printf '  [OK]    %-46s -> %s %s\n' "$1" "$hasil" "${4:-}"
  else
    printf '  [GAGAL] %-46s -> %s (harapan %s) %s\n' "$1" "$hasil" "$2" "$(badan "$3")"
    GAGAL=1
  fi
}

echo "API: $API"
echo "A = $EMAIL_A"
echo "B = $EMAIL_B"
echo

echo "Persiapan"
for email in "$EMAIL_A" "$EMAIL_B"; do
  r=$(req -X POST "$API/auth/register" -H "$JSON" \
    -d "{\"nama\":\"${email%%.*}\",\"email\":\"$email\",\"password\":\"$PASSWORD\"}")
  periksa "daftar ${email%%@*}" 201 "$r"
done
TOKEN_A=$(ambil access_token "$(req -X POST "$API/auth/login" -d "username=$EMAIL_A&password=$PASSWORD")")
TOKEN_B=$(ambil access_token "$(req -X POST "$API/auth/login" -d "username=$EMAIL_B&password=$PASSWORD")")
AUTH_A="Authorization: Bearer $TOKEN_A"
AUTH_B="Authorization: Bearer $TOKEN_B"

KEGIATAN='{"judul":"Makan siang milik B","tanggal":"'$TANGGAL'","selesai":true,"tipe":"pengeluaran","nominal":15000,"kategori":"Makan"}'
r=$(req -X POST "$API/kegiatan" -H "$JSON" -H "$AUTH_B" -d "$KEGIATAN")
ID=$(ambil id "$(badan "$r")")
periksa "B  POST   /kegiatan" 201 "$r" "(id $ID)"
echo

echo "A mencoba membaca kegiatan B"
r=$(req "$API/kegiatan" -H "$AUTH_A")
periksa "A  GET    /kegiatan" 200 "$r" "$(badan "$r")"
[[ $(badan "$r") == "[]" ]] || { echo "  [GAGAL] daftar milik A tidak kosong"; GAGAL=1; }
r=$(req "$API/kegiatan/$ID" -H "$AUTH_A")
periksa "A  GET    /kegiatan/$ID" 404 "$r" "$(badan "$r")"
r=$(req "$API/laporan/harian?tanggal=$TANGGAL" -H "$AUTH_A")
JUMLAH=$(ambil jumlah_kegiatan "$(badan "$r")")
periksa "A  GET    /laporan/harian?tanggal=$TANGGAL" 200 "$r" "(jumlah_kegiatan $JUMLAH)"
[[ $JUMLAH == 0 ]] || { echo "  [GAGAL] laporan A ikut menghitung kegiatan B"; GAGAL=1; }
echo

echo "A mencoba mengubah kegiatan B"
r=$(req -X PUT "$API/kegiatan/$ID" -H "$JSON" -H "$AUTH_A" \
  -d '{"judul":"Diubah A","tanggal":"'$TANGGAL'","tipe":"tanpa"}')
periksa "A  PUT    /kegiatan/$ID" 404 "$r" "$(badan "$r")"
r=$(req -X PATCH "$API/kegiatan/$ID" -H "$JSON" -H "$AUTH_A" -d '{"selesai":false}')
periksa "A  PATCH  /kegiatan/$ID" 404 "$r" "$(badan "$r")"
echo

echo "A mencoba menghapus kegiatan B"
r=$(req -X DELETE "$API/kegiatan/$ID" -H "$AUTH_A")
periksa "A  DELETE /kegiatan/$ID" 404 "$r" "$(badan "$r")"
echo

echo "Kegiatan B tetap utuh"
r=$(req "$API/kegiatan/$ID" -H "$AUTH_B")
periksa "B  GET    /kegiatan/$ID" 200 "$r"
B_JUDUL=$(ambil judul "$(badan "$r")")
B_SELESAI=$(ambil selesai "$(badan "$r")")
if [[ $B_JUDUL == "Makan siang milik B" && $B_SELESAI == true ]]; then
  echo "  [OK]    judul \"$B_JUDUL\", selesai $B_SELESAI (tidak berubah)"
else
  echo "  [GAGAL] data B berubah: judul \"$B_JUDUL\", selesai $B_SELESAI"
  GAGAL=1
fi
r=$(req "$API/kegiatan/$ID")
periksa "-  GET    /kegiatan/$ID tanpa token" 401 "$r" "$(badan "$r")"
echo

if [[ $GAGAL == 0 ]]; then
  echo "HASIL: semua langkah sesuai. A tidak dapat membaca, mengubah, maupun menghapus kegiatan B."
else
  echo "HASIL: ada langkah yang tidak sesuai."
fi
exit "$GAGAL"
