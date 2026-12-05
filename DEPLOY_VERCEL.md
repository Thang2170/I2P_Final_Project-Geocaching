# Putting StepQuest online with Vercel + Neon + Cloudinary

When this is done, anyone can open **https://YOUR-PROJECT.vercel.app** on their phone. It's https,
so GPS and the camera work.

| Part | What it keeps | Why it's needed |
|---|---|---|
| **Vercel** | runs the Flask app | free hosting with https |
| **Neon** | the database (players, coins, treasures, hunts…) | Vercel's disk is wiped on every restart, so SQLite can't live there |
| **Cloudinary** | treasure photos and handmade `.glb` models | same reason: uploaded files would vanish |

About 30–40 minutes. You make the three accounts yourself (Claude never creates accounts).
On your laptop nothing changes: without these settings the app still uses `instance/geohunt.db`.

> Simpler alternative: PythonAnywhere keeps a normal disk, so it needs none of this (see `DEPLOY.md`).

---

## 0. Before you start

1. All tests pass: `python -m unittest`
2. Push the branch to GitHub (Vercel deploys from GitHub):
   ```powershell
   git push -u origin feature/vercel-neon
   ```
3. Have your **OpenRouteService key** ready.
4. Make a **login secret** (a long random text) and keep it for step 3:
   ```powershell
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

## 1. Neon: the database

1. Go to **neon.tech** and sign up (free plan).
2. **Create project** → name `stepquest`, Postgres version: the default,
   **Region: AWS Asia Pacific (Singapore)** (the closest to Taiwan, so pages load faster).
   The app runs in Singapore too: `vercel.json` says `"regions": ["sin1"]`. Keep the two together.
   Vercel's default is Washington D.C., and then every database question crosses the Pacific twice
   (about 0.2 s each, and a page asks several).
3. On the project dashboard press **Connect**. Keep **Connection pooling ON** (Vercel opens many short
   connections; the pooler handles that). Copy the connection string. It looks like:
   ```
   postgresql://neondb_owner:XXXX@ep-something-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require
   ```
   This is your **DATABASE_URL**. It contains a password: never put it in GitHub.

You don't create any tables: the app does that itself the first time it starts (`db.create_all()`).

**Check the database clock once.** The app saves times in UTC, and PostgreSQL shifts them by its own
time zone, so it must be UTC. In Neon's **SQL Editor** run `SHOW timezone;`. If the answer is not
`UTC`, `GMT` or `Etc/UTC`, run `ALTER DATABASE neondb SET timezone TO 'UTC';` once (use your
database's name if it isn't `neondb`). A database set to Taiwan time made "seconds ago" 8 hours off
in the PostgreSQL tests.

### Put the demo data into Neon (from your laptop)

In PowerShell, in the project folder, with the venv on:
```powershell
$env:DATABASE_URL = "postgresql://...paste yours..."
```
```powershell
python seed_demo.py
```
```powershell
Remove-Item Env:DATABASE_URL
```
The last line matters: without it, your laptop keeps using Neon instead of `instance/geohunt.db`
until you close the window.

Before a rehearsal, `python reset_demo.py` works the same way (set `DATABASE_URL` first).

## 2. Cloudinary: photos and 3D models

1. Go to **cloudinary.com** and sign up (free plan).
2. Open the **Dashboard** (or *Settings → API Keys*). Copy the **API environment variable**. It looks like:
   ```
   CLOUDINARY_URL=cloudinary://123456789012345:abcdEFGHijkl@your-cloud-name
   ```
   Keep only the part after `CLOUDINARY_URL=`. It contains your API secret: never put it in GitHub.
3. *Settings → Security*: if there is an option that blocks delivering **raw / ZIP / PDF files**,
   allow it, or handmade `.glb` models won't load. Photos work either way.

## 3. Vercel: the app

1. Go to **vercel.com** and sign up **with your GitHub account**.
2. **Add New… → Project** → import `I2P_Final_Project-Geocaching`.
3. Settings on the import screen:
   - **Framework Preset:** `Other`
   - **Root Directory:** leave as it is (the repo root)
   - Build and output settings: leave empty. `vercel.json` already says what to do.
4. Open **Environment Variables** and add these (Name → Value):

   | Name | Value |
   |---|---|
   | `DATABASE_URL` | the Neon connection string from step 1 |
   | `SECRET_KEY` | the random text from step 0 |
   | `CLOUDINARY_URL` | `cloudinary://…` from step 2 |
   | `ORS_API_KEY` | your OpenRouteService key |
   | `ADMIN_USERS` | `admin` (comma-separated usernames that may open /admin) |
   | `STEPQUEST_WEATHER` | `on` (or `off` if routes feel slow) |

5. Press **Deploy**. After a minute or two you get an address like `stepquest-xyz.vercel.app`.

**Which branch?** Vercel publishes your **production branch** (usually `main`) at the main address. A push to any
other branch, like `feature/vercel-neon`, gets its own **Preview** address (listed under *Deployments*).
For the demo, either merge into `main` or use the Preview address. Environment variables are set per
environment: tick **Production** *and* **Preview** when you add them.

## 4. Check it

1. Open the address. You should see the **login title screen** (a random pixel world).
2. Log in as `demo_player` (password in `DEMO.md`). If you skipped the demo data, register a new
   player; the name `admin` gets the admin page.
3. Open the map on your **phone**: allow location and check the route draws.
4. *Hide a treasure* with a photo, then open the treasure: the photo should load from `res.cloudinary.com`.
5. **Log out, wait 15 minutes, log in again.** Your coins are still there, so the data really lives in Neon.

If something fails: Vercel → your project → **Logs** (or the deployment → *Functions*). The last error
says what went wrong.

| Problem | Likely cause |
|---|---|
| "Internal Server Error" on every page | `DATABASE_URL` missing or mistyped. Check it ends with `?sslmode=require` |
| You log in, then the next page asks you to log in again | `SECRET_KEY` not set (or only for Preview): each copy of the app made its own key. The app now refuses to start on Vercel without it, and the Logs say "SECRET_KEY is not set". Add it for Production **and** Preview, then **Redeploy** |
| Logged in on one address, logged out on another | The main address and a Preview address keep separate logins: use one address |
| Photo upload says it failed | `CLOUDINARY_URL` missing or mistyped |
| Routes are dashed straight lines | `ORS_API_KEY` missing: that's the built-in fallback |
| The first page after a quiet hour takes 2–5 s | Normal: Vercel and Neon both sleep when idle and wake on the first visit |
| Handmade 3D model doesn't load in the viewer | Cloudinary blocks raw files: see step 2.3 |

## Speed Insights (how fast the site is for real visitors)

1. Vercel → your project → **Speed Insights** → **Enable**.
2. Redeploy once. Every page then loads Vercel's small measuring script (only on Vercel, never on your laptop).
3. Open the site on a few phones. After real visits, the **Speed Insights** tab shows scores per page
   (how quickly the page shows something, how quickly it reacts to a tap, whether things jump around).

`vercel.json` sends every address to Flask except `/_vercel/...`, so Vercel can serve its own script.

## 5. Updating later

Push to GitHub: Vercel deploys again by itself. The database and files stay, because they live in
Neon and Cloudinary, not on Vercel.

## Practise on a copy, not on the live data

Neon can make a **branch**: a copy of the database you can change freely. Use it for rehearsals and
for `reset_demo.py`, so the live site keeps its real players:

1. Neon → your project → **Branches** → make a new branch from `main` and name it `rehearsal`.
2. Copy that branch's connection string (it has its own address).
3. On your laptop: `$env:DATABASE_URL = "postgresql://...the rehearsal branch..."`, then run
   `python reset_demo.py`, then `Remove-Item Env:DATABASE_URL`.
4. To show the rehearsal copy online, put that address in Vercel's **Preview** environment only.

Delete the branch when you are done. The live database is never touched.

## What changed in the code (for the team)

- `deploy_config.py`: reads `DATABASE_URL`; turns Neon's address into `postgresql+psycopg://…`;
  reconnects cleanly after Neon sleeps (`pool_pre_ping`) and works through Neon's pooler.
- `storage.py`: one place that saves and serves uploads. With `CLOUDINARY_URL` set the files go to
  Cloudinary (their addresses are kept in a small new `stored_files` table); otherwise
  `instance/photos` and `instance/models`, as before. Used by `photo_api.py` and `collectible_api.py`.
- `app.py`: uses `deploy_config`; starts even when it can't write `instance/secret_key`
  (but set `SECRET_KEY` online, or logins won't last).
- `api/index.py` + `vercel.json`: Vercel runs the Flask app as one function and sends every page to it.
  `.vercelignore` keeps the venv, the local database and the tests out of the upload.
- `requirements.txt`: `psycopg[binary]` (the Postgres driver) and `cloudinary`.

## Honest limits

- Not yet run against a real Neon database or Cloudinary account (the tests fake both).
- Postgres is stricter than SQLite: text longer than a column allows is refused instead of saved.
  If a form suddenly errors online, that's the first thing to check in the Vercel logs.
- The free plans have limits (database size, monthly storage and traffic). Fine for a class demo; check
  each site's pricing page before you invite a lot of people.
- The local AI coach (Ollama) doesn't run on Vercel; the Health page uses the Python rules there.
