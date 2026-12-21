<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/hero-dark.jpg">
  <source media="(prefers-color-scheme: light)" srcset="docs/readme/hero-light.jpg">
  <img alt="Doto: stay organized, one task at a time. The dashboard shows four lists and the Study list open beside them." src="docs/readme/hero-light.jpg" width="100%">
</picture>

<h3>A calm to-do list that is the same on every device ✅</h3>

<p>Make a list, add what needs doing, tick it off. Sign in on your phone or your laptop and it is all there.<br>Your lists are yours: nobody else can read or change them.</p>

<p>
  <a href="https://github.com/Bolajiomo99/Doto/actions/workflows/checks.yml"><img alt="Checks" src="https://github.com/Bolajiomo99/Doto/actions/workflows/checks.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-7C3AED"></a>
  <img alt="Status: design" src="https://img.shields.io/badge/status-design-B14CF5">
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
  <a href="#-putting-it-online"><b>Deploy</b></a> ·
  <a href="#-security"><b>Security</b></a> ·
  <a href="#-if-something-goes-wrong"><b>Help</b></a>
</p>

</div>

---

## 📍 Where it stands

> [!NOTE]
> **There is no app code here yet.** The design and the plan are being finished first. Sections marked 🔜 describe how things will work, and get checked and corrected when the code lands.

- [x] Requirements written down, with how each one is checked
- [x] Architecture and data model proposed
- [x] Repository, licence and secret scanning
- [ ] Every screen designed in Figma
- [ ] Core app: accounts, lists and items
- [ ] Live on Railway over HTTPS
- [ ] Stretch goals

## ✨ What Doto does

🔜 This is the plan for the first version.

<table>
<tr>
<td width="50%" valign="top">

### 🗂️ Lists
- Create a list and give it a name
- Rename it whenever you like
- Delete it, after an "are you sure?"
- See how many items are still open in each one

</td>
<td width="50%" valign="top">

### ☑️ Items
- Add, edit and delete
- Tick off, and untick if you were too quick
- Done items are struck through, so what is left stands out

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 👤 Your account
- Sign up with email and password
- Stay signed in when you refresh or come back
- Clear messages when something is wrong, like a password that does not match

</td>
<td width="50%" valign="top">

### 📱 Everywhere
- Saved on the server, so every device shows the same lists
- Made for a phone screen and for a desktop browser

</td>
</tr>
</table>

<details>
<summary><b>Once all of that works: the extras</b></summary>
<br>

- Due dates, with overdue items highlighted
- Drag and drop to reorder
- Filter by All, Open and Done, and clear completed
- Password reset by email, or sign in with Google or GitHub
- Share a list with someone
- Full keyboard use and screen-reader labels
- Light and dark mode
- Automated tests on every push

</details>

The full checklist is in [docs/requirements.md](docs/requirements.md).

## 🎨 The design

<img alt="The Doto dashboard: navigation on the left, task totals across the top, four lists, and the Study list with open and completed tasks" src="docs/readme/dashboard.jpg" width="100%">

<sub>This is the design, not a screenshot of a running app. The names and tasks are examples.</sub>

All screens live in the **[Figma file](https://www.figma.com/design/xiUx1RRuxIsBdIVAYqcwTs/To-Do-List?node-id=0-1)**. If the code and Figma disagree, Figma wins.

## 🏗️ How it's built

🔜 Python, Supabase and Railway are decided. FastAPI, Jinja and HTMX are the recommendation.

```mermaid
flowchart LR
  B["📱 💻 Browser"] -- "HTTPS" --> A["Doto<br/>Python on Railway"]
  A -- "sign up, log in" --> S["Supabase Auth"]
  A -- "queries as the signed-in user" --> D[("Supabase Postgres<br/>row level security")]
```

| Part | Tool | What it does |
| --- | --- | --- |
| Web app | Python, FastAPI, Jinja, HTMX | Serves the pages and handles every action |
| Accounts | Supabase Auth | Keeps passwords (hashed) and sessions |
| Data | Supabase Postgres | Keeps lists and items, and refuses to hand over anyone else's |
| Hosting | Railway | Runs the app on a public HTTPS address |

The data model, sign-in flow and reasons are in [docs/architecture.md](docs/architecture.md).

### What lives where

| Path | What's inside |
| --- | --- |
| [`docs/requirements.md`](docs/requirements.md) | Everything Doto must do, and how to check it |
| [`docs/architecture.md`](docs/architecture.md) | How the pieces fit, the data model, how users are kept apart |
| [`.env.example`](.env.example) | Every setting the app needs, with no real values |
| [`.github/`](.github) | The secret scan, and templates for issues and pull requests |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | How changes are made |
| [`SECURITY.md`](SECURITY.md) | The security rules, and what to do if a key leaks |

## 🧑‍💻 Run it yourself

### You need

| What | Check it with |
| --- | --- |
| [Git](https://git-scm.com/downloads) | `git --version` |
| [Python](https://www.python.org/downloads/) 3.12 or newer | `python3 --version` (Windows: `py --version`) |
| A free [Supabase](https://supabase.com) account | |

### 1. Get the code

```bash
git clone https://github.com/Bolajiomo99/Doto.git
cd Doto
```

While the repository is private, this works only for people the owner has given access.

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

### 3. Create your own Supabase project

1. In the [Supabase dashboard](https://supabase.com/dashboard), choose **New project**. Use one just for development.
2. When it is ready, open **Settings → API Keys** and copy the **publishable** key. It starts with `sb_publishable_`.
3. Copy the project URL too. It looks like `https://your-project-id.supabase.co`, and the **Connect** button shows it.

Leave the **secret** key where it is. Doto does not need it.

### 4. Fill in your settings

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
| `SUPABASE_URL` | Your project URL |
| `SUPABASE_PUBLISHABLE_KEY` | The key starting with `sb_publishable_` |

Git ignores `.env`. Keep it that way.

### 5. Start it 🔜

This step arrives with the first code: installing the packages, creating the tables and starting the app at `http://localhost:8000`. Steps 1 to 4 can be done today.

## 🚂 Putting it online

🔜 Checked and completed at the first deployment.

1. In [Railway](https://railway.com), create a project from this GitHub repository.
2. Add the settings from the table above as **Variables**, with these differences:

   | Variable | In production |
   | --- | --- |
   | `APP_ENV` | `production` |
   | `APP_BASE_URL` | The public `https://` address |
   | `APP_SECRET_KEY` | A new random value, not your local one |
   | `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | From a separate production Supabase project |

3. Under **Settings → Networking**, generate a public domain. Railway provides HTTPS for it.
4. In Supabase, set **Authentication → URL Configuration → Site URL** to that address, so links in emails come back to the right place.
5. Go through [docs/requirements.md](docs/requirements.md) on the live site.

## 🔒 Security

> [!IMPORTANT]
> Never commit `.env` or paste a key into code, an issue or a pull request.

- **Passwords** are handled by Supabase Auth and stored only as hashes.
- **Your data is yours.** The database checks who is asking on every query. Changing an id in the address bar finds nothing.
- **Keys stay out of git.** Every push to `main` and every pull request is scanned, history included.

The details, and what to do if a key leaks, are in [SECURITY.md](SECURITY.md).

## 🩹 If something goes wrong

| You see | Try this |
| --- | --- |
| `Repository not found` when cloning | The repository is private. Sign in to Git with an account that has access |
| `python3: command not found` | On Windows use `py`. Otherwise install Python from the link above |
| PowerShell says running scripts is disabled | Run `Set-ExecutionPolicy -Scope Process RemoteSigned`, then activate again |
| `No secrets` fails on a pull request | A key is in the history. Replace the key first, then follow [SECURITY.md](SECURITY.md) |

## 📜 License

[MIT](LICENSE). Use it, change it and share it, as long as the copyright notice stays with it.

<div align="center">
<br>
<sub>Made by <a href="https://github.com/Bolajiomo99">@Bolajiomo99</a></sub>
</div>
