# Deploy on a Linode VPS

Follow this once. You do not need to know the code. After it works, merging a pull request into `main` updates the live app.

You need:

- An Ubuntu VPS on Linode, and its IP address (four numbers like `172.234.12.34`)
- A way you already log in (a password is fine)
- Admin access to the GitHub repo

The app does not open on the public IP. Leave port 22 open. Do not open port 8000. A domain, if you want one, is step 7 and uses the nginx already on the VPS.

## 1. Check Docker

Log in to the VPS and run:

```bash
docker --version
docker compose version
```

If both print a version, Docker is already installed. Do not install it again. Installing a second copy fails with `containerd.io : Conflicts: containerd`.

If `docker` is missing:

```bash
sudo apt update
sudo apt install -y docker.io docker-compose-v2
sudo systemctl enable --now docker
```

## 2. Create the app folder and secret file

Still on the VPS. This file stays on the server. It is never committed.

```bash
sudo mkdir -p /opt/plat4-ai
sudo chown "$USER:$USER" /opt/plat4-ai
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the long string that prints. Create the file:

```bash
nano /opt/plat4-ai/.env
```

Paste this, with your string after `DJANGO_SECRET_KEY=`:

```text
DJANGO_SECRET_KEY=paste-the-long-string-here
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
BIND_ADDRESS=127.0.0.1
WEB_PORT=8000
SQLITE_PATH=/data/db.sqlite3
RUN_MIGRATIONS=true
```

Save (`Ctrl-O`, Enter) and exit (`Ctrl-X`). Then:

```bash
chmod 600 /opt/plat4-ai/.env
```

If you are not root, add yourself to the Docker group, log out, and log back in:

```bash
sudo usermod -aG docker "$USER"
```

## 3. Make a key GitHub can use

On your Mac, in Terminal:

```bash
cd ~
ssh-keygen -t ed25519 -f linode_deploy -N "" -C "github-actions-plat4-ai"
```

Press Enter if it asks about overwriting only when you mean to replace an old key. This writes two files in your home folder:

- `linode_deploy.pub` goes on the server. One line, starts with `ssh-ed25519`.
- `linode_deploy` goes in GitHub. It starts with `-----BEGIN OPENSSH PRIVATE KEY-----`. Do not put this file on the server.

You can keep logging in with your password. This key is only for GitHub Actions.

## 4. Let that key log in

On your Mac, print the public line:

```bash
cat ~/linode_deploy.pub
```

Copy that whole line. Log in to the VPS the way you already do, then:

```bash
mkdir -p ~/.ssh && chmod 700 ~/.ssh
cat >> ~/.ssh/authorized_keys
```

The terminal waits. Paste the line, press Enter, then press `Ctrl-D`. Then:

```bash
chmod 600 ~/.ssh/authorized_keys
```

From your Mac, test it. Use your Linode IP and the same username you just used (`root` if you log in as root):

```bash
ssh -i ~/linode_deploy -o IdentitiesOnly=yes USER@YOUR_LINODE_IP
```

A shell with no password prompt means it worked. If it asks for a password, the line was pasted for a different user, or it never landed in `authorized_keys`.

## 5. Add the GitHub secrets

On the Mac, copy each value, then in the GitHub repo open **Settings → Secrets and variables → Actions → New repository secret**.

```bash
pbcopy < ~/linode_deploy
```

Paste that into a secret named `LINODE_SSH_KEY`.

```bash
ssh-keyscan -p 22 YOUR_LINODE_IP | pbcopy
```

Paste that into a secret named `LINODE_KNOWN_HOSTS`. The text is a few lines, and each line starts with the Linode IP.

Create two more secrets by typing the values:

| Name | Value |
| --- | --- |
| `LINODE_HOST` | The Linode IP |
| `LINODE_USER` | The user from step 4, usually `root` |

Skip `LINODE_SSH_PORT`. Empty means port 22.

Then **Settings → Actions → General → Workflow permissions → Read and write permissions → Save**.

**Settings → Branches → Add rule** for `main`, and require a pull request before merging. Leave the approval count at 0 if you are the only person on the repo. GitHub will not let you approve your own pull request.

## 6. Deploy

Push this repo to `main`, or merge a pull request into `main`. You can also open **Actions → CI → Run workflow** on `main`.

The first run needs the `.env` file from step 2 and the secrets from step 5. A green **Deploy to Linode** job means the app is running.

Log in to the VPS and create the admin user:

```bash
cd /opt/plat4-ai
docker compose exec web python manage.py createsuperuser
```

On your Mac, open a tunnel and leave that terminal open:

```bash
ssh -L 8000:127.0.0.1:8000 USER@YOUR_LINODE_IP
```

In the browser, open http://127.0.0.1:8000/. Admin is at http://127.0.0.1:8000/admin/.

## 7. Open it on a domain

Skip this if an SSH tunnel is enough. Use the nginx that is already installed. Do not install Caddy beside it. Both want ports 80 and 443.

At the domain host, add an A record for the name you want, pointing at the Linode IP. In the Linode Cloud Firewall, allow inbound TCP 80 and 443. Leave 8000 closed.

On your Mac, from this repo, copy the script up and run it. Replace the domain with yours. DNS must already show the Linode IP, or the certificate step fails.

```bash
scp deploy/nginx/install-site.sh USER@YOUR_LINODE_IP:/tmp/install-site.sh
ssh USER@YOUR_LINODE_IP
sudo sh /tmp/install-site.sh cashflow.example.com
```

The script adds one nginx site, gets a Let's Encrypt certificate with Certbot, and updates `/opt/plat4-ai/.env`. Other nginx sites stay as they are. Static files stay inside the container. Nginx only forwards the whole site, including `/static/`, to `127.0.0.1:8000`.

Then open `https://cashflow.example.com`. Later merges do not touch this nginx site.

### Class Sortie on the same VPS

Class Sortie (the `class-sortie` repo) can use this same nginx. It is a separate Docker stack and a separate hostname. Its own container already runs nginx for the teacher site, the API, and its static files. The VPS nginx only terminates HTTPS and forwards to that container.

| App | Hostname | VPS nginx forwards to |
| --- | --- | --- |
| This cashflow app | your cashflow domain | `127.0.0.1:8000` |
| Class Sortie | your Class Sortie domain | `127.0.0.1:8080` |

Ports 80 and 443 belong to the one nginx on the host. Do not give Class Sortie those ports, and do not run its development compose on the VPS: that compose publishes port 8000 and would take this app's port. Use the production compose, and publish it on localhost only. In the Class Sortie `.env`:

```text
HTTP_PORT=127.0.0.1:8080
PUBLIC_BASE_URL=https://sortie.example.com
DJANGO_ALLOWED_HOSTS=sortie.example.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://sortie.example.com
DJANGO_SECURE_COOKIES=1
DJANGO_SECURE_SSL_REDIRECT=0
```

Leave `DJANGO_SECURE_SSL_REDIRECT` at 0. The host nginx already redirects HTTP to HTTPS. After that stack is up, add its site. This does not change `/opt/plat4-ai/.env`.

```bash
sudo sh /tmp/install-site.sh sortie.example.com 8080
```

Each hostname is its own file under `/etc/nginx/sites-available/`. Removing one site does not stop the other app.

## After the first deploy

Merging into `main` ships a new version. The accounts and transactions stay on the server. To redeploy the current `main` without a new commit, use **Actions → CI → Run workflow**.

To undo a bad release, revert that merge and merge the revert.

Backups, PostgreSQL, and other setup notes are in [DEPLOYMENT.md](DEPLOYMENT.md).
