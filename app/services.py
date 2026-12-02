from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook

from app.db import get_db, row_to_dict, rows_to_list, audit


def product_icon(name: str) -> str:
    """Lucide icon name by product text (bank / loan related)."""
    n = (name or "").lower()
    if "subsidis" in n or "субсид" in n:
        return "badge-percent"
    if "housing" in n or "uy-joy" in n or "жилищ" in n or "ipotek" in n:
        return "home"
    if "online" in n or "onlayn" in n:
        return "smartphone"
    if "offline" in n or "oflayn" in n:
        return "building-2"
    if "educat" in n or "ta'lim" in n or "talim" in n or "образоват" in n:
        return "graduation-cap"
    if "car" in n or "auto" in n or "avto" in n:
        return "car"
    if "factor" in n or "faktor" in n:
        return "file-spreadsheet"
    if "investment" in n or "invest" in n:
        return "trending-up"
    if "working capital" in n or "aylanma" in n or "оборот" in n:
        return "wallet"
    if "micro" in n or "mikro" in n:
        return "coins"
    return "landmark"


def list_periods(active_only: bool = False) -> list[dict]:
    q = "SELECT * FROM periods"
    if active_only:
        q += " WHERE archived = 0"
    q += " ORDER BY id DESC"
    with get_db() as conn:
        return rows_to_list(conn.execute(q).fetchall())


def get_period(period_id: int | None) -> dict | None:
    with get_db() as conn:
        if period_id:
            return row_to_dict(conn.execute("SELECT * FROM periods WHERE id = ?", (period_id,)).fetchone())
        row = conn.execute(
            "SELECT value FROM settings WHERE key = 'default_period_id'"
        ).fetchone()
        if row:
            return row_to_dict(
                conn.execute("SELECT * FROM periods WHERE id = ?", (int(row["value"]),)).fetchone()
            )
        return row_to_dict(conn.execute("SELECT * FROM periods ORDER BY id DESC LIMIT 1").fetchone())


def list_products(active_only: bool = True) -> list[dict]:
    q = "SELECT * FROM products"
    if active_only:
        q += " WHERE active = 1"
    q += " ORDER BY sort_order, id"
    with get_db() as conn:
        return rows_to_list(conn.execute(q).fetchall())


def list_categories(active_only: bool = True) -> list[dict]:
    q = "SELECT * FROM work_categories"
    if active_only:
        q += " WHERE active = 1"
    q += " ORDER BY sort_order, id"
    with get_db() as conn:
        return rows_to_list(conn.execute(q).fetchall())


def get_schedule(period_id: int) -> list[dict]:
    with get_db() as conn:
        products = rows_to_list(
            conn.execute(
                """
                SELECT p.*, t.total_count, t.auto_sum, t.id AS total_row_id, t.notes AS total_notes
                FROM products p
                JOIN product_period_totals t ON t.product_id = p.id AND t.period_id = ?
                WHERE p.active = 1
                ORDER BY p.sort_order, p.id
                """,
                (period_id,),
            ).fetchall()
        )
        details = rows_to_list(
            conn.execute(
                """
                SELECT * FROM product_period_details
                WHERE period_id = ?
                ORDER BY sort_order, id
                """,
                (period_id,),
            ).fetchall()
        )
    by_product: dict[int, list] = {}
    for d in details:
        by_product.setdefault(d["product_id"], []).append(d)

    rows = []
    for p in products:
        children = by_product.get(p["id"], [])
        child_sum = sum(c["count"] for c in children)
        auto = bool(p["auto_sum"])
        display_total = child_sum if auto else int(p["total_count"])
        mismatch = (not auto) and child_sum != int(p["total_count"]) and len(children) > 0
        rows.append(
            {
                **p,
                "display_total": display_total,
                "child_sum": child_sum,
                "mismatch": mismatch,
                "details": children,
            }
        )
    return rows


def get_kpis(period_id: int) -> dict:
    schedule = get_schedule(period_id)
    grand = sum(r["display_total"] for r in schedule)
    details_count = sum(len(r["details"]) for r in schedule)
    mismatches = sum(1 for r in schedule if r["mismatch"])
    chart = [
        {
            "name": r["name_en"],
            "total": r["display_total"],
            "icon": product_icon(r["name_en"]),
        }
        for r in schedule
    ]
    max_chart = max((c["total"] for c in chart), default=0)
    return {
        "grand_total": grand,
        "products": len(schedule),
        "details": details_count,
        "mismatches": mismatches,
        "chart": chart,
        "max_chart": max_chart,
    }


def update_detail_count(detail_id: int, count: int, user_id: int | None = None) -> dict:
    with get_db() as conn:
        old = row_to_dict(conn.execute("SELECT * FROM product_period_details WHERE id = ?", (detail_id,)).fetchone())
        if not old:
            raise ValueError("Detail not found")
        conn.execute("UPDATE product_period_details SET count = ? WHERE id = ?", (count, detail_id))
        # refresh parent total if auto_sum
        tot = row_to_dict(
            conn.execute(
                """
                SELECT * FROM product_period_totals
                WHERE period_id = ? AND product_id = ?
                """,
                (old["period_id"], old["product_id"]),
            ).fetchone()
        )
        if tot and tot["auto_sum"]:
            child_sum = conn.execute(
                """
                SELECT COALESCE(SUM(count), 0) AS s FROM product_period_details
                WHERE period_id = ? AND product_id = ?
                """,
                (old["period_id"], old["product_id"]),
            ).fetchone()["s"]
            conn.execute(
                "UPDATE product_period_totals SET total_count = ? WHERE id = ?",
                (child_sum, tot["id"]),
            )
        audit(conn, user_id, "update", "detail", detail_id, {"count": old["count"]}, {"count": count})
        return {"ok": True, "period_id": old["period_id"], "product_id": old["product_id"]}


def update_total_count(total_id: int, total_count: int, auto_sum: bool | None = None, user_id: int | None = None):
    with get_db() as conn:
        old = row_to_dict(conn.execute("SELECT * FROM product_period_totals WHERE id = ?", (total_id,)).fetchone())
        if not old:
            raise ValueError("Total not found")
        if auto_sum is None:
            auto_sum = bool(old["auto_sum"])
        if auto_sum:
            child_sum = conn.execute(
                """
                SELECT COALESCE(SUM(count), 0) AS s FROM product_period_details
                WHERE period_id = ? AND product_id = ?
                """,
                (old["period_id"], old["product_id"]),
            ).fetchone()["s"]
            total_count = child_sum
        conn.execute(
            "UPDATE product_period_totals SET total_count = ?, auto_sum = ? WHERE id = ?",
            (total_count, 1 if auto_sum else 0, total_id),
        )
        audit(conn, user_id, "update", "total", total_id, dict(old), {"total_count": total_count, "auto_sum": auto_sum})
        return {"ok": True}


def add_detail(period_id: int, product_id: int, category_name: str, count: int, user_id: int | None = None) -> int:
    with get_db() as conn:
        max_sort = conn.execute(
            """
            SELECT COALESCE(MAX(sort_order), 0) AS m FROM product_period_details
            WHERE period_id = ? AND product_id = ?
            """,
            (period_id, product_id),
        ).fetchone()["m"]
        cat = conn.execute(
            "SELECT id FROM work_categories WHERE name_en = ? OR name_uz = ? OR name_ru = ?",
            (category_name, category_name, category_name),
        ).fetchone()
        cur = conn.execute(
            """
            INSERT INTO product_period_details
            (period_id, product_id, category_id, category_name, count, sort_order)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (period_id, product_id, cat["id"] if cat else None, category_name, count, max_sort + 1),
        )
        detail_id = cur.lastrowid
        tot = row_to_dict(
            conn.execute(
                "SELECT * FROM product_period_totals WHERE period_id = ? AND product_id = ?",
                (period_id, product_id),
            ).fetchone()
        )
        if tot and tot["auto_sum"]:
            child_sum = conn.execute(
                "SELECT COALESCE(SUM(count), 0) AS s FROM product_period_details WHERE period_id = ? AND product_id = ?",
                (period_id, product_id),
            ).fetchone()["s"]
            conn.execute("UPDATE product_period_totals SET total_count = ? WHERE id = ?", (child_sum, tot["id"]))
        audit(conn, user_id, "create", "detail", detail_id, None, {"category_name": category_name, "count": count})
        return detail_id


def delete_detail(detail_id: int, user_id: int | None = None) -> None:
    with get_db() as conn:
        old = row_to_dict(conn.execute("SELECT * FROM product_period_details WHERE id = ?", (detail_id,)).fetchone())
        if not old:
            return
        conn.execute("DELETE FROM product_period_details WHERE id = ?", (detail_id,))
        tot = row_to_dict(
            conn.execute(
                "SELECT * FROM product_period_totals WHERE period_id = ? AND product_id = ?",
                (old["period_id"], old["product_id"]),
            ).fetchone()
        )
        if tot and tot["auto_sum"]:
            child_sum = conn.execute(
                "SELECT COALESCE(SUM(count), 0) AS s FROM product_period_details WHERE period_id = ? AND product_id = ?",
                (old["period_id"], old["product_id"]),
            ).fetchone()["s"]
            conn.execute("UPDATE product_period_totals SET total_count = ? WHERE id = ?", (child_sum, tot["id"]))
        audit(conn, user_id, "delete", "detail", detail_id, old, None)


def add_product_to_period(
    period_id: int,
    name_en: str,
    name_uz: str,
    name_ru: str,
    process: str,
    sale_maintenance: str,
    user_id: int | None = None,
) -> int:
    with get_db() as conn:
        max_sort = conn.execute("SELECT COALESCE(MAX(sort_order), 0) AS m FROM products").fetchone()["m"]
        cur = conn.execute(
            """
            INSERT INTO products (name_en, name_uz, name_ru, process, sale_maintenance, sort_order)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name_en, name_uz or name_en, name_ru or name_en, process, sale_maintenance, max_sort + 1),
        )
        product_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO product_period_totals (period_id, product_id, total_count, auto_sum)
            VALUES (?, ?, 0, 1)
            """,
            (period_id, product_id),
        )
        audit(conn, user_id, "create", "product", product_id, None, {"name_en": name_en})
        return product_id


def create_period(label: str, label_uz: str, label_ru: str, label_en: str, user_id: int | None = None) -> int:
    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO periods (label, label_uz, label_ru, label_en, active)
            VALUES (?, ?, ?, ?, 1)
            """,
            (label, label_uz or label, label_ru or label, label_en or label),
        )
        pid = cur.lastrowid
        audit(conn, user_id, "create", "period", pid, None, {"label": label})
        return pid


def recent_audit(limit: int = 20) -> list[dict]:
    with get_db() as conn:
        return rows_to_list(
            conn.execute(
                """
                SELECT a.*, u.username
                FROM audit_log a
                LEFT JOIN users u ON u.id = a.user_id
                ORDER BY a.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        )


def export_xlsx(period_id: int) -> bytes:
    schedule = get_schedule(period_id)
    period = get_period(period_id)
    wb = Workbook()
    ws = wb.active
    ws.title = "Schedule(N2N)"
    header = [
        None,
        "№",
        "Process",
        "Sale / Maintenance",
        "Mapped Product",
        f"Total # of loans processed — {period['label'] if period else ''}",
    ]
    ws.append(header)
    for i, row in enumerate(schedule, start=1):
        ws.append([None, i, row["process"], row["sale_maintenance"], row["name_en"], row["display_total"]])
        for d in row["details"]:
            ws.append([None, None, None, None, d["category_name"], d["count"]])

    ws2 = wb.create_sheet("Total")
    ws2.append(
        [
            None,
            "№",
            "Process",
            "Sale / Maintenance",
            "Mapped Product",
            f"Total # of loans processed — {period['label'] if period else ''}",
        ]
    )
    grand = 0
    for i, row in enumerate(schedule, start=1):
        ws2.append([None, i, row["process"], row["sale_maintenance"], row["name_en"], row["display_total"]])
        grand += row["display_total"]
    ws2.append([None, "Total", None, None, None, grand])

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
