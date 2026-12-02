# Completed Works — Ipoteka bank OTP Group

Python web app (FastAPI) for viewing and administering the **List of Completed Works** Excel report.  
**No Node.js required.**

## Features

- Public read-only Schedule (N2N) + Total + KPIs (no login)
- Admin login for manual data entry / edit / export
- OTP brand colors (`#52AE30`, `#006648`) + Lucide icons
- UZ / RU / EN language switcher
- Seeded from `List of Completed Works.xlsb` (Grand Total **182 827**)

## Setup

```bash
cd completed_works_app
pip install -r requirements.txt
python scripts/seed_from_excel.py
python run.py
```

Optional: pass Excel path

```bash
python scripts/seed_from_excel.py "C:\Users\OrzikulovJP\Downloads\List of Completed Works.xlsb"
```

Open:

- Public: http://127.0.0.1:8000/
- Admin:  http://127.0.0.1:8000/admin/login  
  Login: `admin` / `admin123`

## Demo path

1. Open public home → see KPIs and chart  
2. Schedule / Total — read-only hierarchical table  
3. Admin → login → Schedule editor → change a count → Enter/Save  
4. Export Excel from admin
