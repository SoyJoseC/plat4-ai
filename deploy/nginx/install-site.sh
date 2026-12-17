#!/bin/sh
# Add one hostname to the nginx already on this VPS and ask Certbot for a certificate.
# Each hostname gets its own site file. Other sites, including Class Sortie, stay in place.
#
#   sudo sh deploy/nginx/install-site.sh cashflow.example.com
#   sudo sh deploy/nginx/install-site.sh sortie.example.com 8080
#
# The second argument is the localhost port. This app uses 8000. Class Sortie uses 8080.
# DNS for that name must already point at this VPS, and ports 80 and 443 must be open.

set -eu

domain=${1:-}
port=${2:-8000}
if [ -z "$domain" ] || [ "$domain" = "cashflow.example.com" ]; then
  echo "Usage: sudo sh deploy/nginx/install-site.sh your.domain [local-port]" >&2
  exit 1
fi
case "$port" in
  ''|*[!0-9]*)
    echo "Local port must be a number, for example 8000 or 8080." >&2
    exit 1
    ;;
esac

if ! command -v nginx >/dev/null 2>&1; then
  echo "nginx is not installed on this machine." >&2
  exit 1
fi

site_name=$(printf '%s' "$domain" | tr -c 'A-Za-z0-9.-' '-')
if [ -d /etc/nginx/sites-available ]; then
  site=/etc/nginx/sites-available/"$site_name"
  enabled=/etc/nginx/sites-enabled/"$site_name"
else
  site=/etc/nginx/conf.d/"$site_name".conf
  enabled=""
fi

cat > "$site" <<EOF
server {
    listen 80;
    listen [::]:80;
    server_name ${domain};

    client_max_body_size 20m;

    location / {
        proxy_pass http://127.0.0.1:${port};
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_redirect off;
    }
}
EOF

if [ -n "$enabled" ]; then
  ln -sfn "$site" "$enabled"
fi

nginx -t
systemctl reload nginx

if command -v ufw >/dev/null 2>&1 && ufw status | grep -q "Status: active"; then
  ufw allow 80/tcp
  ufw allow 443/tcp
fi

if ! command -v certbot >/dev/null 2>&1; then
  apt-get update
  apt-get install -y certbot python3-certbot-nginx
fi

certbot --nginx -d "$domain" --redirect --non-interactive --agree-tos --register-unsafely-without-email

if [ "$port" != "8000" ]; then
  echo "https://${domain} now proxies to 127.0.0.1:${port}. This script does not edit that app's env file."
  exit 0
fi

env_file=/opt/plat4-ai/.env
if [ ! -f "$env_file" ]; then
  echo "Certificate is installed. Create ${env_file} before the app will accept ${domain}." >&2
  exit 1
fi

python3 - "$env_file" "$domain" <<'PY'
import sys
from pathlib import Path

path, domain = sys.argv[1], sys.argv[2]
text = Path(path).read_text()
updates = {
    "DJANGO_ALLOWED_HOSTS": f"{domain},localhost,127.0.0.1",
    "DJANGO_CSRF_TRUSTED_ORIGINS": f"https://{domain}",
    "DJANGO_SECURE_COOKIES": "true",
    "BIND_ADDRESS": "127.0.0.1",
}
lines = text.splitlines()
seen = set()
out = []
for line in lines:
    key = line.split("=", 1)[0] if "=" in line and not line.startswith("#") else None
    if key in updates:
        out.append(f"{key}={updates[key]}")
        seen.add(key)
    else:
        out.append(line)
for key, value in updates.items():
    if key not in seen:
        out.append(f"{key}={value}")
Path(path).write_text("\n".join(out).rstrip() + "\n")
PY
chmod 600 "$env_file"

if [ -f /opt/plat4-ai/compose.yaml ]; then
  if (cd /opt/plat4-ai && docker compose up -d --no-build --force-recreate web); then
    echo "https://${domain} now proxies to the app."
  else
    echo "Nginx and the certificate are ready. Deploy the app, then run this script again so the container picks up the domain." >&2
    exit 1
  fi
else
  echo "Nginx and the certificate are ready. Deploy the app, then run this script again so the container picks up the domain."
fi
