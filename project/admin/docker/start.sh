#!/bin/sh
set -e

if [ ! -f vendor/autoload.php ]; then
  composer install --no-interaction --prefer-dist
fi
[ -f .env ] || touch .env

# APP_KEY harus "base64:" + 32 byte acak. Kunci yang salah baru ketahuan
# sebagai error 500 di browser, jadi diperiksa di sini lebih dulu.
if ! php -r '$k = (string) getenv("APP_KEY");
  if (str_starts_with($k, "base64:")) { $k = base64_decode(substr($k, 7), true); }
  exit(is_string($k) && strlen($k) === 32 ? 0 : 1);'; then
  echo "ADMIN_APP_KEY di .env tidak valid. Isi dengan keluaran perintah ini (termasuk awalan base64:):" >&2
  echo '  echo "base64:$(openssl rand -base64 32)"' >&2
  exit 1
fi
mkdir -p storage/framework/cache storage/framework/sessions \
         storage/framework/views storage/logs bootstrap/cache \
         storage/app/public/produk

# Foto produk (disk public) disajikan panel lewat /storage. Tautan relatif agar
# berlaku di container maupun di laptop. Folder yang sama di-mount ke API (/media).
[ -L public/storage ] || ln -s ../storage/app/public public/storage

echo "Menunggu tabel milik FastAPI (Alembic)..."
until php artisan db:table users >/dev/null 2>&1; do sleep 2; done

php artisan migrate --force          # hanya tabel milik Laravel (admins, sessions, cache, jobs)
php artisan db:seed --force          # akun admin pertama dari ADMIN_EMAIL/ADMIN_PASSWORD
php artisan filament:upgrade         # salin aset CSS/JS Filament ke public/

exec frankenphp php-server --root public/ --listen :8080
