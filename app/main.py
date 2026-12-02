from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Form, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from app.auth import authenticate, get_current_user, login_user, logout_user
from app.db import get_db, init_db, rows_to_list
from app.i18n import period_label, product_name, t
from app import services

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Completed Works — Ipoteka bank OTP Group")
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY", "ipoteka-otp-completed-works-dev"))
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.globals["t"] = t
templates.env.globals["product_name"] = product_name
templates.env.globals["period_label"] = period_label
templates.env.globals["product_icon"] = services.product_icon


@app.on_event("startup")
def on_startup():
    init_db()
    # Auto-seed if empty
    with get_db() as conn:
        n = conn.execute("SELECT COUNT(*) AS c FROM periods").fetchone()["c"]
    if n == 0:
        sys_path = str(ROOT)
        if sys_path not in __import__("sys").path:
            __import__("sys").path.insert(0, sys_path)
        from scripts.seed_from_excel import seed

        seed()


def lang_from(request: Request) -> str:
    lang = request.query_params.get("lang") or request.cookies.get("lang") or "uz"
    if lang not in ("uz", "ru", "en"):
        lang = "uz"
    return lang


def base_ctx(request: Request, **extra):
    lang = lang_from(request)
    user = get_current_user(request)
    periods = services.list_periods()
    period_id = request.query_params.get("period")
    period = services.get_period(int(period_id) if period_id else None)
    ctx = {
        "request": request,
        "lang": lang,
        "user": user,
        "periods": periods,
        "period": period,
        "is_admin_area": str(request.url.path).startswith("/admin"),
    }
    ctx.update(extra)
    return ctx


def set_lang_cookie(response: Response, lang: str):
    response.set_cookie("lang", lang, max_age=60 * 60 * 24 * 365)


# ─── Public pages ─────────────────────────────────────────────


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    ctx = base_ctx(request)
    kpis = services.get_kpis(ctx["period"]["id"]) if ctx["period"] else None
    response = templates.TemplateResponse("public/home.html", {**ctx, "kpis": kpis})
    set_lang_cookie(response, ctx["lang"])
    return response


@app.get("/schedule", response_class=HTMLResponse)
def schedule_public(request: Request):
    ctx = base_ctx(request)
    schedule = services.get_schedule(ctx["period"]["id"]) if ctx["period"] else []
    kpis = services.get_kpis(ctx["period"]["id"]) if ctx["period"] else None
    response = templates.TemplateResponse(
        "public/schedule.html",
        {**ctx, "schedule": schedule, "kpis": kpis, "editable": False},
    )
    set_lang_cookie(response, ctx["lang"])
    return response


@app.get("/total", response_class=HTMLResponse)
def total_public(request: Request):
    ctx = base_ctx(request)
    schedule = services.get_schedule(ctx["period"]["id"]) if ctx["period"] else []
    kpis = services.get_kpis(ctx["period"]["id"]) if ctx["period"] else None
    response = templates.TemplateResponse(
        "public/total.html",
        {**ctx, "schedule": schedule, "kpis": kpis},
    )
    set_lang_cookie(response, ctx["lang"])
    return response


# ─── Admin auth ───────────────────────────────────────────────


@app.get("/admin/login", response_class=HTMLResponse)
def admin_login_page(request: Request):
    if get_current_user(request):
        return RedirectResponse("/admin", status_code=302)
    ctx = base_ctx(request, error=None)
    return templates.TemplateResponse("admin/login.html", ctx)


@app.post("/admin/login")
def admin_login(request: Request, username: str = Form(...), password: str = Form(...)):
    user = authenticate(username.strip(), password)
    if not user:
        ctx = base_ctx(request, error=t(lang_from(request), "login_error"))
        return templates.TemplateResponse("admin/login.html", ctx, status_code=401)
    login_user(request, user)
    return RedirectResponse("/admin", status_code=302)


@app.get("/admin/logout")
def admin_logout(request: Request):
    logout_user(request)
    return RedirectResponse("/", status_code=302)


def require_admin_html(request: Request):
    user = get_current_user(request)
    if not user:
        return None
    return user


# ─── Admin pages ──────────────────────────────────────────────


@app.get("/admin", response_class=HTMLResponse)
def admin_dashboard(request: Request):
    if not require_admin_html(request):
        return RedirectResponse("/admin/login", status_code=302)
    ctx = base_ctx(request)
    kpis = services.get_kpis(ctx["period"]["id"]) if ctx["period"] else None
    audit = services.recent_audit(15)
    return templates.TemplateResponse("admin/dashboard.html", {**ctx, "kpis": kpis, "audit": audit})


@app.get("/admin/works/schedule", response_class=HTMLResponse)
def admin_schedule(request: Request):
    if not require_admin_html(request):
        return RedirectResponse("/admin/login", status_code=302)
    ctx = base_ctx(request)
    schedule = services.get_schedule(ctx["period"]["id"]) if ctx["period"] else []
    kpis = services.get_kpis(ctx["period"]["id"]) if ctx["period"] else None
    cats = services.list_categories()
    return templates.TemplateResponse(
        "admin/schedule.html",
        {**ctx, "schedule": schedule, "kpis": kpis, "categories": cats, "editable": True},
    )


@app.get("/admin/works/total", response_class=HTMLResponse)
def admin_total(request: Request):
    if not require_admin_html(request):
        return RedirectResponse("/admin/login", status_code=302)
    ctx = base_ctx(request)
    schedule = services.get_schedule(ctx["period"]["id"]) if ctx["period"] else []
    kpis = services.get_kpis(ctx["period"]["id"]) if ctx["period"] else None
    return templates.TemplateResponse("admin/total.html", {**ctx, "schedule": schedule, "kpis": kpis})


@app.get("/admin/periods", response_class=HTMLResponse)
def admin_periods(request: Request):
    if not require_admin_html(request):
        return RedirectResponse("/admin/login", status_code=302)
    ctx = base_ctx(request)
    return templates.TemplateResponse("admin/periods.html", ctx)


@app.post("/admin/periods")
async def admin_periods_create(request: Request):
    user = require_admin_html(request)
    if not user:
        return RedirectResponse("/admin/login", status_code=302)
    form = await request.form()
    services.create_period(
        form.get("label", "New period"),
        form.get("label_uz", ""),
        form.get("label_ru", ""),
        form.get("label_en", ""),
        user_id=user["id"],
    )
    return RedirectResponse("/admin/periods", status_code=302)


@app.get("/admin/products", response_class=HTMLResponse)
def admin_products(request: Request):
    if not require_admin_html(request):
        return RedirectResponse("/admin/login", status_code=302)
    ctx = base_ctx(request)
    products = services.list_products(active_only=False)
    return templates.TemplateResponse("admin/products.html", {**ctx, "products": products})


@app.get("/admin/categories", response_class=HTMLResponse)
def admin_categories(request: Request):
    if not require_admin_html(request):
        return RedirectResponse("/admin/login", status_code=302)
    ctx = base_ctx(request)
    categories = services.list_categories(active_only=False)
    return templates.TemplateResponse("admin/categories.html", {**ctx, "categories": categories})


@app.get("/admin/audit", response_class=HTMLResponse)
def admin_audit(request: Request):
    if not require_admin_html(request):
        return RedirectResponse("/admin/login", status_code=302)
    ctx = base_ctx(request)
    return templates.TemplateResponse("admin/audit.html", {**ctx, "audit": services.recent_audit(100)})


@app.get("/admin/export")
def admin_export(request: Request):
    user = require_admin_html(request)
    if not user:
        return RedirectResponse("/admin/login", status_code=302)
    ctx = base_ctx(request)
    data = services.export_xlsx(ctx["period"]["id"])
    filename = f"Completed_Works_{ctx['period']['id']}.xlsx"
    return StreamingResponse(
        iter([data]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ─── Admin JSON APIs (mutations) ──────────────────────────────


@app.post("/api/details/{detail_id}/count")
async def api_update_detail(detail_id: int, request: Request):
    user = get_current_user(request)
    if not user:
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    body = await request.json()
    count = int(body.get("count", 0))
    if count < 0:
        return JSONResponse({"error": "count must be >= 0"}, status_code=400)
    result = services.update_detail_count(detail_id, count, user_id=user["id"])
    kpis = services.get_kpis(result["period_id"])
    schedule = services.get_schedule(result["period_id"])
    return {"ok": True, "kpis": kpis, "schedule": schedule}


@app.post("/api/totals/{total_id}")
async def api_update_total(total_id: int, request: Request):
    user = get_current_user(request)
    if not user:
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    body = await request.json()
    services.update_total_count(
        total_id,
        int(body.get("total_count", 0)),
        body.get("auto_sum"),
        user_id=user["id"],
    )
    return {"ok": True}


@app.post("/api/details")
async def api_add_detail(request: Request):
    user = get_current_user(request)
    if not user:
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    body = await request.json()
    detail_id = services.add_detail(
        int(body["period_id"]),
        int(body["product_id"]),
        str(body["category_name"]).strip(),
        int(body.get("count", 0)),
        user_id=user["id"],
    )
    return {"ok": True, "id": detail_id}


@app.delete("/api/details/{detail_id}")
def api_delete_detail(detail_id: int, request: Request):
    user = get_current_user(request)
    if not user:
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    services.delete_detail(detail_id, user_id=user["id"])
    return {"ok": True}


@app.post("/api/products")
async def api_add_product(request: Request):
    user = get_current_user(request)
    if not user:
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    body = await request.json()
    pid = services.add_product_to_period(
        int(body["period_id"]),
        str(body["name_en"]).strip(),
        str(body.get("name_uz") or body["name_en"]).strip(),
        str(body.get("name_ru") or body["name_en"]).strip(),
        str(body.get("process") or "Monitoring and error correction"),
        str(body.get("sale_maintenance") or "Maintenance"),
        user_id=user["id"],
    )
    return {"ok": True, "id": pid}


@app.get("/api/schedule")
def api_schedule(request: Request, period: int | None = None):
    p = services.get_period(period)
    if not p:
        return {"schedule": [], "kpis": None}
    return {"schedule": services.get_schedule(p["id"]), "kpis": services.get_kpis(p["id"])}
