# Microburbs Sandbox — Single-file Flask dashboard

This small demo is a single-file Flask application that queries the Microburbs Sandbox API and renders a minimal dashboard (HTML/CSS/JS embedded in `app.py`).

Files
- `app.py` — single-file Flask app that serves UI at `/` and a proxy API at `/api/properties`.

Requirements
- Python 3.13+ (should work on 3.10+ but created for 3.13+)
- Flask (only dependency)

Install

Windows (PowerShell):
```powershell
python -m pip install --upgrade pip
python -m pip install Flask
```

Windows (CMD):
```
python -m pip install --upgrade pip
python -m pip install Flask
```

Run (example)

Windows PowerShell (set env var then run):
```powershell
# set the sandbox token for the shell session (optional; defaults to 'test')
$env:SANDBOX_API_TOKEN = 'test'
python .\app.py
```

Windows CMD:
```
set SANDBOX_API_TOKEN=test
python app.py
```

Open your browser at http://127.0.0.1:5000

Notes
- The app uses `SANDBOX_API_TOKEN` to call the Microburbs Sandbox. For quick demos use `test` (the app defaults to `test` when the env var is not set).
- If the Sandbox returns a non-200 status, or if the returned `results` array is empty/unparseable, the server will return a deterministic MOCK dataset and set `source: "mock"`. The UI will display a subtle banner: "Sandbox token is limited; showing sample data." This keeps the UI stable even when the Sandbox is limited.
- The UI computes median and averages client-side using vanilla JS (no external libs). Prices are formatted with `en-AU` locale.
- Land size parsing is robust: numeric values are extracted from strings like `"605 m²"`. Values like `"nan"` or `"None"` are ignored when computing averages.

How the API works (server)
- GET `/api/properties?suburb=<name>&property_type=<opt>`
- Proxies the call to the SANDBOX_API_URL with Authorization Bearer token.
- Returns normalized JSON: `{ "items": [ {address, price, beds, baths, land_size, type}, ... ], "source": "api"|"mock" }`

How to push to a private GitHub repo and share access

1. Create a private repo on GitHub (via web UI). Do not add secrets in code; rely on env vars.
2. Locally initialize a git repo and push:

PowerShell / CMD:
```powershell
cd path\to\project\d\Mini_project
git init
git add app.py README.md
git commit -m "Add microburbs sandbox dashboard single-file app"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-private-repo>.git
git push -u origin main
```

3. To share access, in the GitHub repo settings -> Manage access -> Invite collaborators (use their GitHub username or email) or create a GitHub Team.

Security & tokens
- For private tokens or secrets, use GitHub Secrets / environment variables in CI. Do not commit tokens into the repo.

Troubleshooting
- If you see the yellow banner that says sample data is being shown, it means the app fell back to the internal mock. This is expected for the `test` token in some sandbox environments.
- If the page doesn't load, ensure Flask is installed and that the server started without error. If port 5000 is occupied, set `FLASK_RUN_PORT` or use `FLASK_RUN_HOST` environment variables.

Feedback & improvements
- Add sorting or paging to the table
- Add CSV export
- Add server-side caching for repeated queries

License
- MIT (for demo code)
