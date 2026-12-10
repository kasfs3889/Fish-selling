# Custom CMS (Flask)

## Features
- Admin login at `/login`, dashboard at `/admin`
- Create/edit/delete pages; publish/unpublish
- Site name, accent colour, header text and custom CSS settings
- Custom code snippets (HTML/JS) that can be enabled/disabled
- SQLite database

## Run locally
1. Install Python 3.10+
2. `pip install -r requirements.txt`
3. Set environment variables:
   - `SECRET_KEY` = long random secret
   - `ADMIN_USERNAME` = your admin username
   - `ADMIN_PASSWORD` = a strong unique password
4. `python app.py`
5. Open `http://localhost:5000/login`

For Windows PowerShell:
`$env:ADMIN_USERNAME="admin"; $env:ADMIN_PASSWORD="your-strong-password"; $env:SECRET_KEY="long-random-secret"; python app.py`

## Deploy to Render
1. Upload this folder to a GitHub repository.
2. In Render choose **New + > Blueprint** and select the repo (or create a Web Service).
3. For a manual Web Service use:
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app`
4. Add environment variables `SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`.
5. Deploy, then visit `/login`.

## IMPORTANT: database persistence
The included SQLite database is suitable for local testing. Render Free Web Services have an ephemeral filesystem, so database changes may be lost when the service restarts or redeploys. For a live site, use a managed PostgreSQL database and adapt the database layer, or attach persistent storage on a plan that supports it. Do not store important production data only in `cms.db`.

## Security notes
- Change the default username/password by setting environment variables. There is no hard-coded default password; login is disabled until `ADMIN_PASSWORD` or `ADMIN_PASSWORD_HASH` is configured.
- Never expose this admin panel publicly without HTTPS and a strong password.
- Snippets are trusted administrator code and execute in visitors' browsers when enabled. Only add code you wrote or fully trust.
- Back up your database regularly.
