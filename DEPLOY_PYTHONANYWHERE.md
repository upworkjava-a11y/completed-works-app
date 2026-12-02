# Deploy Completed Works → PythonAnywhere

Your site will be like: `https://YOURUSERNAME.pythonanywhere.com`

## 0) Create account

1. Sign up: https://www.pythonanywhere.com  
2. Note your **username** (US host: `pythonanywhere.com`, EU: `eu.pythonanywhere.com`)

---

## Method A — Classic Web app + WSGI (recommended for free)

### 1. Upload code

In PythonAnywhere **Files**:

- Create folder: `/home/YOURUSERNAME/completed_works_app`
- Upload the project files there (or use Bash `git clone` if you push to GitHub)

Easiest from your PC: zip the folder (without `.tools`, `__pycache__`, `.venv`) and upload/unzip.

### 2. Virtualenv + packages (Bash console)

```bash
cd ~
mkvirtualenv cwvenv --python=python3.10
cd ~/completed_works_app
pip install -r requirements.txt
pip install a2wsgi
python scripts/seed_from_excel.py
```

(Seed uses built-in Excel numbers if the `.xlsb` is not on the server.)

### 3. Create Web app

1. **Web** → **Add a new web app** → **Manual configuration** → Python 3.10  
2. Open **WSGI configuration file**, delete the default content, put:

```python
import sys
path = "/home/YOURUSERNAME/completed_works_app"
if path not in sys.path:
    sys.path.insert(0, path)

from wsgi import application
```

3. **Virtualenv**: `/home/YOURUSERNAME/.virtualenvs/cwvenv`  
4. **Static files** (optional but faster):

| URL        | Directory                                              |
|------------|--------------------------------------------------------|
| `/static/` | `/home/YOURUSERNAME/completed_works_app/app/static`    |

5. Click **Reload**

### 4. Open site

`https://YOURUSERNAME.pythonanywhere.com`  
Admin: `/admin/login` → `admin` / `admin123`  **(change password after deploy)**

---

## Method B — ASGI / FastAPI (`pa` CLI, experimental)

In Bash on PythonAnywhere:

```bash
mkvirtualenv cwvenv --python=python3.10
cd ~/completed_works_app
pip install -r requirements.txt
python scripts/seed_from_excel.py

pa website create --domain YOURUSERNAME.pythonanywhere.com \
  --command '/home/YOURUSERNAME/.virtualenvs/cwvenv/bin/uvicorn --app-dir /home/YOURUSERNAME/completed_works_app --uds ${DOMAIN_SOCKET} app.main:app'
```

(ASGI has no static-file mapping UI; FastAPI already serves `/static`.)

---

## After deploy

- Free web apps can **expire after ~1 month** of inactivity — open the site or reload in Web tab.  
- Scheduled Task on your Windows PC is **not** needed for PA.  
- Cloudflare tunnel is **not** needed anymore.

## Update code later

Upload changed files → Bash:

```bash
workon cwvenv
cd ~/completed_works_app
pip install -r requirements.txt
```

Then **Web → Reload**.
