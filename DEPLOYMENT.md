# Running and deploying XCD Cashflow

For a Linode VPS, follow [LINODE.md](LINODE.md). This file is the longer notes:
local setup, backups, PostgreSQL, and Cloud Run.

The same Django app runs directly with Python or in a Linux container. SQLite
is the default. Set `DATABASE_URL` to use PostgreSQL. Changing that variable
selects a database; it does not move existing data. Use the backup workflow below.

## Development server

Install Python 3.12 or newer. From the repository root, in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:DJANGO_DEBUG = 'true'
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

On Linux/macOS use `source .venv/bin/activate` and `export DJANGO_DEBUG=true`.
Open http://127.0.0.1:8000/; admin is at `/admin/`. Stop with Ctrl+C. Code
changes reload automatically. SQLite lives in `db.sqlite3` at the repository
root. Debug mode lets the development server serve the bundled static assets.

```powershell
python manage.py test
python manage.py makemigrations --check --dry-run
```

After changing models, run `makemigrations cashflow`, review the generated
migration, then run `migrate`. The development server is for local development.

## Local container with persistent SQLite

Install Docker Desktop with Linux containers and start its engine.

```powershell
docker compose up -d --build
docker compose logs -f web
docker compose exec web python manage.py createsuperuser
```

Open http://localhost:8000/. Compose binds to the local machine only. Migrations
run at startup, Gunicorn serves requests, and WhiteNoise serves assets collected
during the image build. SQLite is stored at `/data/db.sqlite3` in Compose's named
`cashflow_data` volume (Docker prefixes the name with the Compose project name).

```powershell
docker compose stop
docker compose start
docker compose down
```

All three preserve the volume. `docker compose down -v` deletes the data volume.
Keep the same Compose project name/directory when restarting to reuse it.
For an update, export a backup first, then run `docker compose up -d --build`.
Existing host `db.sqlite3` files are not automatically imported into the volume.

Management commands also work without starting Gunicorn:

```powershell
docker compose run --rm web python manage.py check
docker compose run --rm web python manage.py test
```

## External PostgreSQL

Create an empty database and a database user with permission to create tables.
Provide `DATABASE_URL` in the shell or a root `.env` file for Compose:

```text
DATABASE_URL=postgresql://USER:URL_ENCODED_PASSWORD@HOST:5432/DATABASE?sslmode=require
DJANGO_SECRET_KEY=replace-with-a-long-random-secret
```

Compose passes these variables into the container. Django itself does not load
`.env` files: when running directly, set `$env:DATABASE_URL = '...'` in PowerShell
or `export DATABASE_URL='...'` in Bash. Use your provider's required TLS options;
percent-encode special characters in credentials. Docker's `localhost` refers to
the container, so use `host.docker.internal` for a host database on Docker Desktop.

Restart with `docker compose up -d --build`. When `DATABASE_URL` is present it
takes precedence over `SQLITE_PATH`. Remove it to return to SQLite. Switching
backends preserves the original database but does not copy any records.

## Export, restore, and migrate finance data

Open **Import / Export** in the sidebar and download a JSON backup. On the new
installation, open the same page and upload it. A new installation must have
no accounts, categories, incomes, expenses, or transfers. Admin users may exist.
The importer never deletes or merges finance data. A repeated import is rejected.

The version 1 format includes all five models, inactive records, Decimal money
as strings, transaction dates, notes, and audit timestamps. References are remapped
to new destination IDs. Current balances are recalculated. Users, passwords,
sessions, environment settings, and database credentials are excluded. Create
admin users separately on the destination. The current format is XCD only.

Stop other users/writers while exporting or importing so that the backup covers
a consistent history. Import validates model rules and references in one database
transaction; any invalid record rolls back the complete import. Maximum import
size is 20 MB. Keep backups private and outside the container and source control.

Direct Python commands:

```powershell
New-Item -ItemType Directory -Force backups
python manage.py export_finance backups/finance.json
# On the empty destination, after configuring its database:
python manage.py migrate
python manage.py import_finance backups/finance.json --dry-run
python manage.py import_finance backups/finance.json
```

Export refuses to overwrite an existing file. Use a different filename for each
backup. Dry-run validates everything and rolls back without saving records.

Container commands (export from the source, then import on the destination):

```powershell
New-Item -ItemType Directory -Force backups
docker compose exec web python manage.py export_finance /tmp/finance.json
docker compose cp web:/tmp/finance.json backups/finance.json
# On the destination, with its empty database and web container running:
docker compose cp backups/finance.json web:/tmp/restore.json
docker compose exec web python manage.py import_finance /tmp/restore.json --dry-run
docker compose exec web python manage.py import_finance /tmp/restore.json
```

For SQLite to PostgreSQL: export while still connected to SQLite, configure
`DATABASE_URL`, recreate the container to apply the environment and migrations,
then import. Compare account balances and transaction counts before resuming
edits. Retain the source database and the backup until you verify the destination.
To restore over an occupied installation, use a separate empty database rather
than deleting finance records. Database-native backups are appropriate for full
disaster recovery including Django users and sessions.

## Google Cloud Run with Cloud SQL PostgreSQL

The app's finance pages currently have no application login requirement. Keep
Cloud Run private behind IAM (or configure an authenticated gateway before sharing
it). Do not deploy real finance data with `--allow-unauthenticated`.
Cloud Run container-local SQLite is ephemeral and unsuitable for durable data;
use Cloud SQL PostgreSQL. The service listens on Cloud Run's injected `PORT`.

In a billed Google Cloud project, enable Cloud Run, Cloud Build, Artifact Registry,
Cloud SQL Admin, and Secret Manager APIs. Create an Artifact Registry Docker
repository named `cashflow`, a Cloud SQL PostgreSQL instance with public IP for
the managed socket connection, an empty database, and its user. Use the same
region. Create a dedicated runtime service account with `roles/cloudsql.client`
and Secret Manager accessor permission on the two secrets below. The deployer
also needs permission to build/deploy and act as that service account.

Create `cashflow-django-secret` with a random Django secret and
`cashflow-database-url` with this value (encode credentials as necessary):

```text
postgresql://USER:PASSWORD@/DATABASE?host=%2Fcloudsql%2FPROJECT%3AREGION%3AINSTANCE
```

In Cloud Shell (Bash), replace all uppercase placeholders. Build the image:

```bash
gcloud builds submit --tag REGION-docker.pkg.dev/PROJECT/cashflow/app:v1
```

Run migrations once as a job before deploying the service:

```bash
gcloud run jobs create cashflow-migrate \
  --image REGION-docker.pkg.dev/PROJECT/cashflow/app:v1 --region REGION \
  --service-account SERVICE_ACCOUNT_EMAIL \
  --set-cloudsql-instances PROJECT:REGION:INSTANCE \
  --set-secrets DJANGO_SECRET_KEY=cashflow-django-secret:latest,DATABASE_URL=cashflow-database-url:latest \
  --command python --args manage.py,migrate,--noinput --tasks 1 --max-retries 0
gcloud run jobs execute cashflow-migrate --region REGION --wait
gcloud run deploy cashflow \
  --image REGION-docker.pkg.dev/PROJECT/cashflow/app:v1 --region REGION \
  --service-account SERVICE_ACCOUNT_EMAIL --no-allow-unauthenticated \
  --add-cloudsql-instances PROJECT:REGION:INSTANCE \
  --set-secrets DJANGO_SECRET_KEY=cashflow-django-secret:latest,DATABASE_URL=cashflow-database-url:latest \
  --set-env-vars RUN_MIGRATIONS=false,DJANGO_SECURE_COOKIES=true
```

Get the deployed URL from the command output. Set `DJANGO_ALLOWED_HOSTS` to its
hostname and `DJANGO_CSRF_TRUSTED_ORIGINS` to its full HTTPS origin in the service
environment settings. For subsequent releases, update the job's image with
`gcloud run jobs update`, execute it successfully, then deploy the same image.

Grant your Google identity `roles/run.invoker` for this service and access it
through an authenticated gateway or `gcloud run services proxy cashflow --region
REGION`. If using the local HTTP proxy for uploads, configure its localhost
origin as trusted; secure cookies require HTTPS for cookie-based admin sessions.
Use the Import / Export page through the authenticated connection to migrate the
finance backup; Cloud Run has no `docker exec` shell. A migration job handles the
schema, whereas importing the JSON handles the finance records.

See Google's [container contract](https://cloud.google.com/run/docs/container-contract),
[Cloud SQL connection guide](https://cloud.google.com/sql/docs/postgres/connect-instance-cloud-run),
and [migration jobs guide](https://cloud.google.com/blog/topics/developers-practitioners/running-database-migrations-cloud-run-jobs).

## Troubleshooting

- Docker daemon unavailable: start Docker Desktop's Linux engine.
- Styles missing in direct development: set `DJANGO_DEBUG=true` or run
  `python manage.py collectstatic --noinput` for production static serving.
- Connection refused: check the database hostname, firewall/network and credentials.
- Import rejected as nonempty: select a fresh database; retrying never duplicates data.
- CSRF errors: use the configured host/origin and matching HTTPS cookie settings.
- Lost SQLite data after recreation: verify the same named volume is mounted at `/data`.
