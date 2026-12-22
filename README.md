<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/hero-dark.jpg">
  <source media="(prefers-color-scheme: light)" srcset="docs/readme/hero-light.jpg">
  <img alt="Doto: stay organized, one task at a time. The dashboard shows four lists and the Study list open beside them." src="docs/readme/hero-light.jpg" width="100%">
</picture>

<h3>A calm to-do list that is the same on every device ✅</h3>

<p>Make a list, add what needs doing, tick it off. Sign in on your phone or your laptop and it is all there.<br>Your lists are yours: nobody else can read or change them.</p>

<p><a href="https://doto.up.railway.app"><b>Open Doto → doto.up.railway.app</b></a></p>

<p>
  <a href="https://github.com/Bolajiomo99/Doto/actions/workflows/checks.yml"><img alt="Checks" src="https://github.com/Bolajiomo99/Doto/actions/workflows/checks.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-7C3AED"></a>
  <img alt="Status: live" src="https://img.shields.io/badge/status-live-3FCF8E">
  <img alt="Python" src="https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white">
  <img alt="Supabase" src="https://img.shields.io/badge/Supabase-3FCF8E?logo=supabase&logoColor=white">
  <img alt="Railway" src="https://img.shields.io/badge/Railway-0B0D0E?logo=railway&logoColor=white">
</p>

<p>
  <a href="#-where-it-stands"><b>Status</b></a> ·
  <a href="#-what-doto-does"><b>Features</b></a> ·
  <a href="#-the-design"><b>Design</b></a> ·
  <a href="#%EF%B8%8F-how-its-built"><b>How it's built</b></a> ·
  <a href="#-run-it-yourself"><b>Run it</b></a> ·
  <a href="#-tests"><b>Tests</b></a> ·
  <a href="#-putting-it-online"><b>Deploy</b></a> ·
  <a href="#-emails-google-and-github"><b>Emails and sign-in</b></a> ·
  <a href="#-security"><b>Security</b></a> ·
  <a href="#-if-something-goes-wrong"><b>Help</b></a> ·
  <a href="#%EF%B8%8F-known-issues"><b>Known issues</b></a> ·
  <a href="#-the-team"><b>Team</b></a>
</p>

</div>

---

## 📍 Where it stands

- [x] Requirements written down, with how each one is checked
- [x] Every screen designed in Figma
- [x] Core app: accounts, lists and items
- [x] Automated tests, including one account trying to get at another's data
- [x] Live on Railway over HTTPS
- [x] Extras: due dates, reordering, filters, light and dark mode, sharing a list
- [x] Extras: password reset by email, Google and GitHub sign-in

## ✨ What Doto does

<table>
<tr>
<td width="50%" valign="top">

### 🗂️ Lists
- Start from a few ready-made lists, or make your own
- Give each one a name and an icon, and change them whenever you like
- Delete one, after an "are you sure?"
- See how many tasks are still open in each
- Share one with other people, who can edit it or only look. Each invitation is a link that works once, for one email address

</td>
<td width="50%" valign="top">

### ☑️ Tasks
- Add, edit and delete, with an undo after deleting
- Tick off, and untick if you were too quick
- Done tasks are struck through, so what is left stands out
- Give a task a due date. Overdue ones are marked, and **Today** gathers what is due from every list
- Drag tasks into your own order, or move them with the keyboard
- Filter by All, Open and Completed, and clear the completed ones

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 👤 Your account
- Sign up with a name, email and password, or continue with Google or GitHub
- Forgot your password? Get a link by email and set a new one
- Stay signed in when you refresh or come back
- Clear messages when something is wrong, like a password that does not match
- Change your name or password, log out other devices, or delete the account and everything in it

</td>
<td width="50%" valign="top">

### 📱 Everywhere
- Saved on the server, so every device shows the same lists
- Made for a phone screen and for a desktop browser
- Light mode, dark mode, or whichever your device uses
- Help, contact, privacy and terms pages, written for this app

</td>
</tr>
</table>

<img alt="Doto on a desktop: totals across the top, two lists, and the Study list open with due dates, one overdue task and one ticked off" src="docs/readme/app-desktop.jpg" width="100%">

<img alt="The same list in dark mode" src="docs/readme/app-desktop-dark.jpg" width="100%">

<img alt="Sharing a list: an email field, a choice between can edit and can view, and the people on the list" src="docs/readme/app-share.jpg" width="100%">

<p align="center">
  <img alt="My Lists on a phone" src="docs/readme/app-phone-lists.jpg" width="31%">
  <img alt="One list on a phone, with a finished task struck through" src="docs/readme/app-phone-list.jpg" width="31%">
  <img alt="The Today page on a phone: one overdue task, one due today and one coming up" src="docs/readme/app-phone-today.jpg" width="31%">
</p>

<sub>Screenshots of the running app, with example names and tasks.</sub>

The full checklist is in [docs/requirements.md](docs/requirements.md).

## 🎨 The design

<img alt="The Doto dashboard: navigation on the left, task totals across the top, four lists, and the Study list with open and completed tasks" src="docs/readme/dashboard.jpg" width="100%">

<sub>This is the design, which also shows features that are still to come. The names and tasks are examples.</sub>

All screens live in the **[Figma file](https://www.figma.com/design/xiUx1RRuxIsBdIVAYqcwTs/To-Do-List?node-id=0-1)**. If the code and Figma disagree, Figma wins.

## 🏗️ How it's built

```mermaid
flowchart LR
  B["📱 💻 Browser"] -- "HTTPS" --> A["Doto<br/>Python on Railway"]
  A -- "sign up, log in" --> S["Supabase Auth"]
  A -- "queries as the signed-in user" --> D[("Supabase Postgres<br/>row level security")]
```

| Part | Tool | What it does |
| --- | --- | --- |
| Web app | Python, FastAPI | Handles every page and action |
| Pages | Jinja, HTMX, plain CSS | Pages are built on the server. HTMX swaps in the part that changed, and everything still works without JavaScript |
| Accounts | Supabase Auth | Keeps passwords (hashed) and sessions |
| Data | Supabase Postgres | Keeps lists and items, and refuses to hand over anyone else's |
| Hosting | Railway | Runs the app on a public HTTPS address |

**What happens when you tick a task**

1. The browser sends a small form with the task's id and a one-off token proving that it came from Doto.
2. Doto checks your session cookie, and renews it if it is about to run out.
3. Doto asks the database to change the task **as you**, not as an administrator.
4. The database checks that the task is yours. If it is not, nothing is found and nothing changes.
5. Doto sends back the updated list and its new open count.

The data model, sign-in flow and reasons are in [docs/architecture.md](docs/architecture.md).

### What lives where

| Path | What's inside |
| --- | --- |
| [`app/main.py`](app/main.py) | Starts the app, sets the security headers and handles error pages |
| [`app/routes/`](app/routes) | One file each for accounts, lists, settings and the public pages |
| [`app/supabase.py`](app/supabase.py), [`app/session.py`](app/session.py) | Talking to Supabase, and keeping you signed in |
| [`app/security.py`](app/security.py) | Form tokens, limits on repeated tries, security headers |
| [`app/templates/`](app/templates), [`app/static/`](app/static) | The pages, styles, icons and font |
| [`app/content/`](app/content) | The words on the help, privacy and terms pages |
| [`supabase/migrations/`](supabase/migrations) | The tables and the rules that keep people's data apart |
| [`tests/`](tests) | The automated tests |
| [`Dockerfile`](Dockerfile) | How the app is packaged for Railway |
| [`docs/requirements.md`](docs/requirements.md) | Everything Doto must do, and how to check it |
| [`docs/architecture.md`](docs/architecture.md) | How the pieces fit, the data model, how users are kept apart |
| [`.env.example`](.env.example) | Every setting the app needs, with no real values |
| [`.github/`](.github) | The automatic checks, and templates for issues and pull requests |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | How changes are made |
| [`SECURITY.md`](SECURITY.md) | The security rules, and what to do if a key leaks |

## 🧑‍💻 Run it yourself

### You need

| What | Check it with |
| --- | --- |
| [Git](https://git-scm.com/downloads) | `git --version` |
| [Python](https://www.python.org/downloads/) 3.12 or newer | `python3 --version` (Windows: `py --version`) |
| [Node.js](https://nodejs.org) 22 or newer, which runs the Supabase command line tool | `node --version` |
| A free [Supabase](https://supabase.com) account, **or** [Docker](https://www.docker.com/products/docker-desktop/) to run Supabase on your own computer | `docker --version` |

### 1. Get the code

```bash
git clone https://github.com/Bolajiomo99/Doto.git
cd Doto
```

### 2. Make a virtual environment

**macOS and Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

Your prompt now starts with `(.venv)`.

### 3. Install the packages

```bash
pip install -r requirements.txt
```

### 4. Get a Supabase to work with

Pick one. Both create the same tables from [`supabase/migrations/`](supabase/migrations).

<details open>
<summary><b>Option A: a free project on supabase.com</b></summary>
<br>

1. In the [Supabase dashboard](https://supabase.com/dashboard), choose **New project**. Use one just for development, and keep the database password it asks you to set.
2. Under **Settings → API Keys**, copy the **publishable** key. It starts with `sb_publishable_`. Leave the **secret** key where it is: Doto does not need it.
3. Copy the project URL. It looks like `https://your-project-id.supabase.co`, and the **Connect** button shows it.
4. Create the tables. Replace `your-project-id` with the part of the URL before `.supabase.co`:

   ```bash
   npx supabase@3.7.0 login
   npx supabase@3.7.0 link --project-ref your-project-id
   npx supabase@3.7.0 db push --remote
   ```

5. Under **Authentication → Sign In / Providers → Email**, set the minimum password length to **8** and turn **Confirm email** off.

   Supabase's built-in email only reaches members of your own Supabase team. With **Confirm email** on, nobody else could finish signing up until you connect an email sender of your own. **Forgot password**, **Google** and **GitHub** stay hidden until then. [Emails, Google and GitHub](#-emails-google-and-github) explains how to switch them on.

</details>

<details>
<summary><b>Option B: everything on your own computer, with Docker</b></summary>
<br>

With Docker running:

```bash
npx supabase@3.7.0 start
npx supabase@3.7.0 status -o env
```

The first run downloads a few gigabytes. It creates the tables for you. From the second command, copy `API_URL` and `PUBLISHABLE_KEY` for the next step. `npx supabase@3.7.0 stop` turns it off again.

</details>

### 5. Fill in your settings

On Windows PowerShell, `cp` works too.

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

The second line prints a random value for `APP_SECRET_KEY`. Open `.env` and fill in:

| Setting | What to put |
| --- | --- |
| `APP_ENV` | `development` |
| `APP_BASE_URL` | `http://localhost:8000` |
| `APP_SECRET_KEY` | The random value you just made |
| `SUPABASE_URL` | Your project URL, or `API_URL` from option B |
| `SUPABASE_PUBLISHABLE_KEY` | The publishable key. Doto refuses to start with a secret one |

Git ignores `.env`. Keep it that way.

### 6. Start it

```bash
uvicorn app.main:app --reload
```

Open <http://localhost:8000>, choose **Sign up free**, pick a starter list and tick something off. Press `Ctrl+C` in the terminal to stop.

Next time, you only need to activate the virtual environment and run that one command.

## 🧪 Tests

The tests use the real app and a real Supabase on your own computer (option B above). They make throwaway accounts, so they refuse to run against a project on the internet.

```bash
pip install -r requirements-dev.txt
export SUPABASE_URL=http://127.0.0.1:54321
export SUPABASE_PUBLISHABLE_KEY=the-PUBLISHABLE_KEY-from-status
pytest
ruff check .
```

In Windows PowerShell, write `$env:SUPABASE_URL = "http://127.0.0.1:54321"` in place of each `export` line.

| File | What it proves |
| --- | --- |
| [`tests/test_accounts.py`](tests/test_accounts.py) | Sign up, log in, log out, staying signed in, and every error message |
| [`tests/test_lists.py`](tests/test_lists.py) | Creating, changing and deleting lists and tasks, and the open counts |
| [`tests/test_privacy.py`](tests/test_privacy.py) | One account cannot see or change another's data, through the pages or by calling the database directly |
| [`tests/test_signin.py`](tests/test_signin.py) | Password reset with a real local email, confirming an address, Google and GitHub, and links that are old or forged |
| [`tests/test_site.py`](tests/test_site.py) | Public pages, security headers, the contact form and error pages |

GitHub runs all of this on every pull request and every push to `main`, together with the secret scan and a build of the Docker image.

## 🚂 Putting it online

You need a [Railway](https://railway.com) account and a Supabase project for the live site, separate from the one you develop with.

1. **Prepare Supabase.** Follow option A above for the live project. Then set **Authentication → URL Configuration → Site URL** to the address the site will have.
2. **Create the service.** In Railway, make a new project from this GitHub repository. Railway finds the `Dockerfile` and uses it.
3. **Add the variables** under the service's **Variables** tab:

   | Variable | In production |
   | --- | --- |
   | `APP_ENV` | `production` |
   | `APP_BASE_URL` | The public address, starting with `https://` |
   | `APP_SECRET_KEY` | A new random value, not your local one |
   | `SUPABASE_URL` | The live project's URL |
   | `SUPABASE_PUBLISHABLE_KEY` | The live project's publishable key |

   Railway sets `PORT` itself.
4. **Set the health check** under **Settings → Deploy** to `/health`. Railway then only switches to a new version once it answers.
5. **Keep the database awake.** Supabase pauses free projects after a week with little use. Point a free monitor such as [UptimeRobot](https://uptimerobot.com) at `/health/database`, with the keyword `database ok`. Each visit asks the database a question, and you get an email if it stops answering.
6. **Keep one replica.** The limits on repeated log-in tries are kept in the app's memory, so a second copy would count separately.
7. **Give it an address** under **Settings → Networking → Generate Domain**. You can edit the name before `.up.railway.app`. Railway provides HTTPS.
8. **Check it.** Go through [docs/requirements.md](docs/requirements.md) on the live site.

After that, every push to `main` goes live by itself.

| Changing | What to do |
| --- | --- |
| Code | Merge to `main`. Railway builds and switches over |
| Tables | Add a file in `supabase/migrations/`, then `npx supabase@3.7.0 db push --remote` **before** merging the code that needs it |
| Back to an older version | Railway → **Deployments** → the older one → **Rollback** |

## 📬 Emails, Google and GitHub

Doto works without these. Until they are set up, it hides the buttons that need them. Everything here happens in the Supabase dashboard, so there is nothing to change in the code or in Railway.

<details>
<summary><b>1. Send emails, for confirming addresses and resetting passwords</b></summary>
<br>

You need an email service that offers SMTP. These steps use [Brevo](https://www.brevo.com), which has a free plan and does not require your own domain.

1. In Brevo, add and verify a sender under **Senders**, then make an SMTP key under **SMTP & API**.
2. In Supabase, open **Authentication → Emails → SMTP Settings**, turn on custom SMTP and fill in the sender, host `smtp-relay.brevo.com`, port `587`, the login Brevo shows, and the key as the password.
3. Under **Authentication → Emails → Templates**, paste these files:

   | Template | Subject | File |
   | --- | --- | --- |
   | Confirm sign up | Confirm your email for Doto | [`confirmation.html`](supabase/templates/confirmation.html) |
   | Reset password | Reset your Doto password | [`recovery.html`](supabase/templates/recovery.html) |
   | Password changed, which also has to be turned on | Your Doto password was changed | [`password_changed.html`](supabase/templates/password_changed.html) |

4. Under **Authentication → Sign In / Providers → Email**, turn **Confirm email** on.

**Forgot password?** appears on the log in page within a minute. Without a domain of your own, some emails land in spam.

</details>

<details>
<summary><b>2. Sign in with GitHub</b></summary>
<br>

1. On GitHub, open **Settings → Developer settings → OAuth Apps → New OAuth App**.
2. Homepage URL: the address of your site. Authorization callback URL: `https://your-project-id.supabase.co/auth/v1/callback`.
3. Make a client secret. In Supabase, open **Authentication → Sign In / Providers → GitHub**, turn it on and paste the client ID and secret.

</details>

<details>
<summary><b>3. Sign in with Google</b></summary>
<br>

1. In the [Google Cloud console](https://console.cloud.google.com/auth/overview), make a project and fill in the consent screen. Choose **External**.
2. Under **Clients**, create one of the type **Web application**. Authorized redirect URI: `https://your-project-id.supabase.co/auth/v1/callback`.
3. In Supabase, open **Authentication → Sign In / Providers → Google**, turn it on and paste the client ID and secret.
4. Under **Audience** in Google, choose **Publish app**. Until then, only the test users you list can sign in.

</details>

Google and GitHub also need **Confirm email** to be on. [The reason](docs/architecture.md#google-and-github) is that a stranger could otherwise sign up with your address first and share your account.

## 🔒 Security

> [!IMPORTANT]
> Never commit `.env` or paste a key into code, an issue or a pull request.

- **Passwords** are handled by Supabase Auth and stored only as hashes.
- **Sessions** are kept in cookies that page scripts cannot read, and only travel over HTTPS on the live site.
- **Reset links** work once, for one hour, and log out every device. The page never says whether an address has an account.
- **Google and GitHub** never give Doto a password, and only confirmed email addresses are joined to an account.
- **Forms** carry a token that other websites cannot guess, and repeated wrong passwords are slowed down.
- **Your data is yours.** The database checks who is asking on every query. Changing an id in the address bar finds nothing.
- **Shared lists open one list only.** An invitation works once, for 7 days, for the address it was made for, and the database keeps only a fingerprint of the link.
- **Keys stay out of git.** Every push to `main` and every pull request is scanned, history included.

The details, and what to do if a key leaks, are in [SECURITY.md](SECURITY.md).

## 🩹 If something goes wrong

| You see | Try this |
| --- | --- |
| `Repository not found` when cloning | Check the address for typos: `https://github.com/Bolajiomo99/Doto.git` |
| `python3: command not found` | On Windows use `py`. Otherwise install Python from the link above |
| PowerShell says running scripts is disabled | Run `Set-ExecutionPolicy -Scope Process RemoteSigned`, then activate again |
| `APP_SECRET_KEY must be at least 32 characters` | Fill in `APP_SECRET_KEY` in `.env`, using the command in step 5 |
| Signing up says to check your email, and nothing arrives | Turn off **Confirm email** (step 4, option A), or connect your own email sender in Supabase |
| There is no **Forgot password**, Google or GitHub button | They need the setup in [Emails, Google and GitHub](#-emails-google-and-github), including **Confirm email** |
| Google says access is blocked, or the app is being tested | Publish the app in the Google Cloud console, under **Audience** |
| Every page after signing in shows an error | The tables are missing. Run the three commands in step 4 |
| `Address already in use` | Something else is on port 8000. Use `uvicorn app.main:app --reload --port 8001`, and change `APP_BASE_URL` to match |
| `supabase start` cannot connect to Docker | Open Docker Desktop and wait until it says it is running |
| `No secrets` fails on a pull request | A key is in the history. Replace the key first, then follow [SECURITY.md](SECURITY.md) |

## ⚠️ Known issues

Everything in the list of features works on the live site. These are the limits we know about:

- **Shared lists do not update by themselves.** When someone else changes a shared list, you see it the next time you open or refresh the page.
- **Sharing sends no email.** Doto gives the owner a link to pass on. It works once, for 7 days, and only for the address it was made for.
- **Doto needs a connection.** There is no offline mode.
- **Emails are limited.** Our email service sends up to 300 a day. Confirmation and password emails come from an address at `brevosend.com`, because Doto has no email domain of its own yet. If one does not arrive, look in the spam folder.
- **One copy of the app runs at a time.** The limits on repeated log-in tries are kept in memory, so they start again after a restart, and a second copy would count separately.

## 👥 The team

Doto is made by the **SabiPass Team**.

| Name | Role |
| --- | --- |
| Koyinsola Samuel | Product Designer |
| Mirian Ndubueze | Product Manager |
| Bolaji Jimoh Adigun ([@Bolajiomo99](https://github.com/Bolajiomo99)) | AI Engineer |

## 📜 License

[MIT](LICENSE). Use it, change it and share it, as long as the copyright notice stays with it.

Doto also includes [HTMX](https://htmx.org) (0BSD), icons from [Lucide](https://lucide.dev) ([ISC](app/static/icons.LICENSE.txt)) and the [Noto Sans](https://fonts.google.com/noto/specimen/Noto+Sans) font ([OFL](app/static/fonts/LICENSE.txt)).

<div align="center">
<br>
<sub>Made by the SabiPass Team</sub>
</div>
