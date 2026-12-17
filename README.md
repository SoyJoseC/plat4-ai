# XCD Cashflow

Personal cashflow tracker for accounts, money in, money out, and transfers. Transfers stay out of income and expense totals. Balances come from the transaction history. Amounts are shown as XCD.

The tracker pages are not behind a login. On a server, keep the app on localhost and open it through an SSH tunnel. Admin is at `/admin/` after you create a superuser.

The interface is adapted from the Material Dashboard template bundled in this repo. The click-by-click Linode setup is [LINODE.md](LINODE.md). Backups, PostgreSQL, and Cloud Run are in [DEPLOYMENT.md](DEPLOYMENT.md).

## Deploy to Linode

Follow [LINODE.md](LINODE.md). Merging into `main` builds the image and restarts the app on the VPS. The server keeps `/opt/plat4-ai/.env` and the database. Open the site through an SSH tunnel at http://127.0.0.1:8000/, or on a domain through the nginx already on the VPS. The public IP does not serve it.

## Run on your laptop

Python 3.12 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DJANGO_DEBUG=true
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Or the same container as the VPS:

```bash
docker compose up --build
docker compose exec web python manage.py createsuperuser
```

Open http://127.0.0.1:8000/. Stop with `docker compose down`.

Tests: `python manage.py test`.

## Backups

**Import / Export** downloads a JSON file of accounts, categories, incomes, expenses, and transfers. Import only works into an installation that has none of those records yet. Users and passwords are not in the file.

On the server, from `/opt/plat4-ai`:

```bash
docker compose exec web python manage.py export_finance /tmp/finance.json
docker compose cp web:/tmp/finance.json ./finance.json
```

## Configuration

| Variable | Role |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required on a server. Long random string. |
| `DJANGO_ALLOWED_HOSTS` | Hostname or IP the browser uses. |
| `BIND_ADDRESS` | `127.0.0.1` (default) or `0.0.0.0`. |
| `WEB_PORT` | Host port. Default `8000`. Container listens on `8080`. |
| `DATABASE_URL` | Unset uses SQLite. Set it to switch to PostgreSQL. Existing rows are not copied. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Full origin, required behind HTTPS. Example: `https://cashflow.example.com`. |
| `DJANGO_SECURE_COOKIES` | `true` when the site is served over HTTPS. |
| `RUN_MIGRATIONS` | Default `true`. The container migrates on startup. |
| `CASHFLOW_IMAGE` | Image to run. Unset on a laptop, so Compose builds `xcd-cashflow:local`. The deploy script sets it on the server. |

## License

Dashboard assets are from [Creative Tim](https://www.creative-tim.com/) Material Dashboard, MIT. See [LICENSE.md](LICENSE.md).
