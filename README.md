# XCD Cashflow

Personal cashflow tracker for accounts, money in, money out, and transfers. Transfers stay out of income and expense totals. Balances come from the transaction history. Amounts are shown as XCD.

The tracker pages are not behind a login. On a server, keep the app on localhost and open it through an SSH tunnel. Admin is at `/admin/` after you create a superuser.

The interface is adapted from the Material Dashboard template bundled in this repo. Longer notes on backups, PostgreSQL, and Cloud Run are in [DEPLOYMENT.md](DEPLOYMENT.md).

## Deploy to Linode

A pull request runs the tests and builds the image. Merging that pull request into `main` is what deploys production. GitHub Actions builds the image, pushes it to GitHub Container Registry, and the Linode box pulls it and restarts. The server keeps `/opt/plat4-ai/.env` and the SQLite volume. It does not keep a git checkout.

Do the server and secret setup once, before the first merge of this workflow. A direct push to `main` also deploys, so turn on branch protection if the rule you want is "approved, then merged."

### 1. Create the VPS

In Linode, create an Ubuntu 24.04 shared CPU (a Nanode is enough). Add your own SSH key so you can log in. Leave the app on localhost. Port 22 has to stay reachable from the internet, because GitHub Actions connects from changing addresses. Leave password login off. Do not open port 8000.

SSH in and install Docker:

```bash
sudo apt update
sudo apt install -y docker.io docker-compose-v2
sudo mkdir -p /opt/plat4-ai
sudo chown "$USER:$USER" /opt/plat4-ai
```

If this user is not root:

```bash
sudo usermod -aG docker "$USER"
```

Log out and back in after that. Then create the env file. This file stays only on the server.

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Put the value in `/opt/plat4-ai/.env`:

```text
DJANGO_SECRET_KEY=the-generated-value
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
BIND_ADDRESS=127.0.0.1
WEB_PORT=8000
SQLITE_PATH=/data/db.sqlite3
RUN_MIGRATIONS=true
```

```bash
chmod 600 /opt/plat4-ai/.env
```

### 2. Give GitHub a deploy key

On your laptop:

```bash
ssh-keygen -t ed25519 -f linode_deploy -N "" -C "github-actions-plat4-ai"
ssh-keyscan -p 22 VPS_IP
```

Append `linode_deploy.pub` to `~/.ssh/authorized_keys` for the user who owns `/opt/plat4-ai` and can run Docker. If that user is not root, it must be in the `docker` group.

In the GitHub repo, open Settings → Secrets and variables → Actions, and add:

| Secret | Value |
| --- | --- |
| `LINODE_HOST` | VPS IP or hostname |
| `LINODE_USER` | SSH user (`root` or the deploy user) |
| `LINODE_SSH_KEY` | Full contents of `linode_deploy`, including the BEGIN and END lines |
| `LINODE_KNOWN_HOSTS` | Full `ssh-keyscan` output |
| `LINODE_SSH_PORT` | Optional. Omit it to use port 22 |

Then Settings → Actions → General → Workflow permissions → **Read and write**. The deploy job needs that to push the image to GHCR.

Settings → Branches → Add a rule for `main` and require a pull request before merging. The workflow deploys every update of `main`, so that rule is what stops a direct push. Require one approval when someone else should sign off. On a personal repo, GitHub will not let you approve your own pull request, so leave the approval count at zero unless a second person can review.

### 3. What a merge does

`.github/workflows/ci.yml` runs three jobs:

- Every pull request runs `python manage.py test` and `makemigrations --check`, then `docker build`.
- A merge to `main` (or a manual **Run workflow** on `main`) builds `ghcr.io/soyjosec/plat4-ai:<commit>`, pushes it, copies `compose.yaml` and `deploy/update.sh` to `/opt/plat4-ai`, and runs the update script.
- The script pulls the new image, starts it, and requests `http://127.0.0.1:8080/` from inside the container. Migrations run on startup. If that check fails and an older container was running, it starts the previous image again.

SQLite stays in the Docker volume `xcd-cashflow_cashflow_data`, mounted at `/data`. `docker compose down` keeps it. `docker compose down -v` deletes it.

After the first green deploy, create the admin user from your laptop:

```bash
ssh USER@VPS_IP
cd /opt/plat4-ai
docker compose exec web python manage.py createsuperuser
```

Open the app through a tunnel. The public IP will not serve it.

```bash
ssh -L 8000:127.0.0.1:8000 USER@VPS_IP
```

Leave that session open and go to http://127.0.0.1:8000/. Admin is at `/admin/`. Create accounts and categories first, then record money in, money out, and transfers.

To ship a change: open a pull request, wait for the tests, get approval, merge. To redeploy the current `main` without a new commit, use Actions → CI → Run workflow.

Export a backup from **Import / Export** before a migration you care about. To undo a bad release, revert the merge and merge that revert. Production follows `main`.

### If you want the VPS IP in the browser

Prefer the tunnel. The tracker has no login, so a public port means anyone who can connect can read and edit every account.

To publish it anyway, set this in `/opt/plat4-ai/.env` and restart with `docker compose up -d --no-build`:

```text
BIND_ADDRESS=0.0.0.0
DJANGO_ALLOWED_HOSTS=YOUR_LINODE_IP
```

In the Linode Cloud Firewall, allow TCP `8000` only from your home IP. Leave SSH open to the internet with key login only, or GitHub Actions cannot deploy. This is plain HTTP. For a domain and HTTPS, put Caddy or nginx on the host, proxy to `127.0.0.1:8000`, set `DJANGO_ALLOWED_HOSTS` to the hostname, `DJANGO_CSRF_TRUSTED_ORIGINS` to `https://your.domain`, and `DJANGO_SECURE_COOKIES=true`.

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
