#!/bin/sh
# Pull the image GitHub Actions just pushed and restart the app.
# Expects CASHFLOW_IMAGE and a pre-created /opt/plat4-ai/.env.
set -eu

APP_DIR=/opt/plat4-ai
cd "$APP_DIR"

if [ ! -f .env ]; then
  echo "Missing ${APP_DIR}/.env. Create it on the server before the first deploy." >&2
  exit 1
fi

if [ -z "${CASHFLOW_IMAGE:-}" ]; then
  echo "CASHFLOW_IMAGE is required." >&2
  exit 1
fi

write_image() {
  target=$1
  tmp=$(mktemp "${APP_DIR}/.env.XXXXXX")
  awk '!/^CASHFLOW_IMAGE=/' .env > "$tmp" || true
  printf '\nCASHFLOW_IMAGE=%s\n' "$target" >> "$tmp"
  chmod 600 "$tmp"
  mv "$tmp" .env
}

wait_healthy() {
  i=0
  while [ "$i" -lt 30 ]; do
    if docker compose exec -T web python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/', timeout=3).read(1)" >/dev/null 2>&1; then
      return 0
    fi
    i=$((i + 1))
    sleep 2
  done
  return 1
}

restore_previous() {
  if [ -f compose.yaml.bak ]; then
    mv compose.yaml.bak compose.yaml
  fi
  if [ -n "$old_image" ]; then
    write_image "$old_image"
  fi
}

old_image=""
container_id=$(docker compose ps -aq web || true)
if [ -n "$container_id" ]; then
  old_image=$(docker inspect -f '{{.Config.Image}}' "$container_id" || true)
fi

write_image "$CASHFLOW_IMAGE"
export CASHFLOW_IMAGE

if ! docker compose pull web; then
  echo "Image pull failed. The running app was left in place." >&2
  restore_previous
  exit 1
fi

docker compose up -d --no-build --remove-orphans web

if ! wait_healthy; then
  echo "New container did not become healthy." >&2
  docker compose logs --tail=100 web >&2 || true
  if [ -n "$old_image" ] && [ "$old_image" != "$CASHFLOW_IMAGE" ]; then
    echo "Rolling back to ${old_image}" >&2
    restore_previous
    export CASHFLOW_IMAGE="$old_image"
    docker compose up -d --no-build --remove-orphans web || true
  else
    restore_previous
  fi
  exit 1
fi

rm -f compose.yaml.bak

repo=${CASHFLOW_IMAGE%:*}
docker images "$repo" --format '{{.Repository}}:{{.Tag}}' | while IFS= read -r ref; do
  [ -n "$ref" ] || continue
  if [ "$ref" != "$CASHFLOW_IMAGE" ] && [ "$ref" != "${repo}:latest" ]; then
    docker rmi "$ref" >/dev/null 2>&1 || true
  fi
done

echo "Deployed ${CASHFLOW_IMAGE}"
