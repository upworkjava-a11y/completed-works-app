"""Seed SQLite from List of Completed Works.xlsb (or fallback hardcoded Excel data)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from passlib.context import CryptContext

from app.db import get_db, init_db

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

DEFAULT_EXCEL = Path(r"C:\Users\OrzikulovJP\Downloads\List of Completed Works.xlsb")

# Exact Excel Schedule(N2N) structure — used if xlsb cannot be read
FALLBACK_SCHEDULE = [
    {
        "product": "Housing loans (market conditions)",
        "total": 44812,
        "details": [
            ("16499 mavjud emaslar", 6390),
            ("Vid operatsiya", 43),
            ("Maydonlar va xonalar soni", 37529),
            ("boshqa xatoliklar(vid, tip, obespecheniya, istochnik, perv vznos, dop inf va h.z)", 850),
        ],
    },
    {
        "product": "Subsidised housing loans",
        "total": 37440,
        "details": [
            ("16499 mavjud emaslar", 4598),
            ("Vid operatsiya", 48),
            ("Maydonlar va xonalar soni", 32471),
            ("boshqa xatoliklar(vid, tip, obespecheniya, istochnik, perv vznos, dop inf va h.z)", 323),
        ],
    },
    {
        "product": "Online Microloan",
        "total": 69950,
        "details": [
            ("16499 mavjud emaslar", 68200),
            ("boshqa xatoliklar(vid, tip, obespecheniya, istochnik, perv vznos, dop inf va h.z)", 1750),
        ],
    },
    {
        "product": "Offline Microloan",
        "total": 21711,
        "details": [
            ("16499 mavjud emaslar", 20314),
            ("Vid operatsiya", 175),
            ("boshqa xatoliklar(vid, tip, obespecheniya, istochnik, perv vznos, dop inf va h.z)", 1222),
        ],
    },
    {
        "product": "Educational loan",
        "total": 712,
        "details": [
            ("16499 mavjud emaslar", 459),
            ("boshqa xatoliklar(vid, tip, obespecheniya, istochnik, perv vznos, dop inf va h.z)", 253),
        ],
    },
    {
        "product": "Car loans (retail)",
        "total": 7437,
        "details": [
            ("16499 mavjud emaslar", 4687),
            ("boshqa xatoliklar(vid, tip, obespecheniya, istochnik, perv vznos, dop inf va h.z)", 2750),
        ],
    },
    {
        "product": "Investment loans (MSE)",
        "total": 136,
        "details": [
            ("16499 mavjud emaslar", 102),
            ("boshqa xatoliklar(vid, tip, obespecheniya, istochnik, perv vznos, dop inf va h.z)", 34),
        ],
    },
    {
        "product": "Working capital loans (MSE)",
        "total": 418,
        "details": [
            ("16499 mavjud emaslar", 332),
            ("Vid operatsiya", 54),
            ("boshqa xatoliklar(vid, tip, obespecheniya, istochnik, perv vznos, dop inf va h.z)", 32),
        ],
    },
    {
        "product": "Investment loans (MLE)",
        "total": 97,
        "details": [
            ("16499 mavjud emaslar", 86),
            ("boshqa xatoliklar(vid, tip, obespecheniya, istochnik, perv vznos, dop inf va h.z)", 11),
        ],
    },
    {
        "product": "Working capital loans (MLE)",
        "total": 109,
        "details": [
            ("16499 mavjud emaslar", 72),
            ("boshqa xatoliklar(vid, tip, obespecheniya, istochnik, perv vznos, dop inf va h.z)", 37),
        ],
    },
    {
        "product": "Commercial factoring (MLE)",
        "total": 5,
        "details": [
            ("Zakritiy liniya bo`lsa faktura sanasi faktoring sanasidan oldin bo`lishi lozim", 5),
        ],
    },
]

PRODUCT_I18N = {
    "Housing loans (market conditions)": ("Uy-joy kreditlari (bozor)", "Жилищные кредиты (рынок)"),
    "Subsidised housing loans": ("Subsidiyali uy-joy kreditlari", "Субсидируемые жилищные кредиты"),
    "Online Microloan": ("Onlayn mikroqarz", "Онлайн микрозайм"),
    "Offline Microloan": ("Oflayn mikroqarz", "Офлайн микрозайм"),
    "Educational loan": ("Ta'lim krediti", "Образовательный кредит"),
    "Car loans (retail)": ("Avtokreditlar (chakana)", "Автокредиты (розница)"),
    "Investment loans (MSE)": ("Investitsiya kreditlari (MSE)", "Инвестиционные кредиты (МСБ)"),
    "Working capital loans (MSE)": ("Aylanma mablag' kreditlari (MSE)", "Кредиты на оборотный капитал (МСБ)"),
    "Investment loans (MLE)": ("Investitsiya kreditlari (MLE)", "Инвестиционные кредиты (ККБ)"),
    "Working capital loans (MLE)": ("Aylanma mablag' kreditlari (MLE)", "Кредиты на оборотный капитал (ККБ)"),
    "Commercial factoring (MLE)": ("Tijorat faktoringi (MLE)", "Коммерческий факторинг (ККБ)"),
}


def parse_xlsb(path: Path) -> list[dict]:
    from pyxlsb import open_workbook

    schedule: list[dict] = []
    current = None
    with open_workbook(str(path)) as wb:
        with wb.get_sheet("Schedule(N2N)") as sheet:
            for i, row in enumerate(sheet.rows()):
                vals = [c.v for c in row]
                if i == 0:
                    continue
                # header
                if vals[1] == "№" or (isinstance(vals[1], str) and vals[1].strip() == "№"):
                    continue
                num = vals[1]
                process = vals[2]
                sale = vals[3]
                mapped = vals[4]
                total = vals[5]
                if mapped is None:
                    continue
                if num is not None and process:
                    current = {
                        "product": str(mapped).strip(),
                        "process": str(process).strip(),
                        "sale_maintenance": str(sale).strip() if sale else "Maintenance",
                        "total": int(total or 0),
                        "details": [],
                    }
                    schedule.append(current)
                elif current is not None:
                    current["details"].append((str(mapped).strip(), int(total or 0)))
    return schedule


def load_schedule(excel_path: Path | None) -> list[dict]:
    if excel_path and excel_path.exists():
        try:
            data = parse_xlsb(excel_path)
            if data:
                print(f"Loaded {len(data)} products from Excel: {excel_path}")
                return data
        except Exception as exc:
            print(f"Excel parse failed ({exc}), using fallback seed.")
    else:
        print("Excel not found, using fallback seed from known Excel contents.")
    return FALLBACK_SCHEDULE


def seed(excel_path: Path | None = None, reset: bool = True) -> None:
    init_db()
    schedule = load_schedule(excel_path or DEFAULT_EXCEL)

    with get_db() as conn:
        if reset:
            for table in (
                "product_period_details",
                "product_period_totals",
                "work_categories",
                "products",
                "periods",
                "audit_log",
                "users",
                "settings",
            ):
                conn.execute(f"DELETE FROM {table}")

        # Admin user
        pw = pwd_context.hash("admin123")
        conn.execute(
            "INSERT INTO users (username, password_hash, name) VALUES (?, ?, ?)",
            ("admin", pw, "Admin"),
        )

        # Period
        cur = conn.execute(
            """
            INSERT INTO periods (label, label_uz, label_ru, label_en, date_from, date_to, active)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            (
                "Sep–Nov (3 months)",
                "Sent–Noy (3 oy)",
                "Сен–Ноя (3 месяца)",
                "Sep–Nov (3 months)",
                "2025-09-01",
                "2025-11-30",
            ),
        )
        period_id = cur.lastrowid

        # Collect unique categories
        cat_names: list[str] = []
        for item in schedule:
            for name, _ in item["details"]:
                if name not in cat_names:
                    cat_names.append(name)

        cat_ids: dict[str, int] = {}
        for i, name in enumerate(cat_names):
            cur = conn.execute(
                """
                INSERT INTO work_categories (name_en, name_uz, name_ru, sort_order)
                VALUES (?, ?, ?, ?)
                """,
                (name, name, name, i + 1),
            )
            cat_ids[name] = cur.lastrowid

        grand = 0
        for i, item in enumerate(schedule):
            name_en = item["product"]
            name_uz, name_ru = PRODUCT_I18N.get(name_en, (name_en, name_en))
            process = item.get("process") or "Monitoring and error correction"
            sale = item.get("sale_maintenance") or "Maintenance"
            cur = conn.execute(
                """
                INSERT INTO products
                (name_en, name_uz, name_ru, process, sale_maintenance, sort_order, active)
                VALUES (?, ?, ?, ?, ?, ?, 1)
                """,
                (name_en, name_uz, name_ru, process, sale, i + 1),
            )
            product_id = cur.lastrowid
            total = int(item["total"])
            grand += total
            conn.execute(
                """
                INSERT INTO product_period_totals (period_id, product_id, total_count, auto_sum)
                VALUES (?, ?, ?, 1)
                """,
                (period_id, product_id, total),
            )
            for j, (cat_name, count) in enumerate(item["details"]):
                conn.execute(
                    """
                    INSERT INTO product_period_details
                    (period_id, product_id, category_id, category_name, count, sort_order)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (period_id, product_id, cat_ids.get(cat_name), cat_name, int(count), j + 1),
                )

        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            ("default_period_id", str(period_id)),
        )
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            ("block_export_on_mismatch", "0"),
        )

    print(f"Seed complete. Period id={period_id}, products={len(schedule)}, grand_total={grand}")
    assert grand == 182827, f"Expected grand total 182827, got {grand}"
    print("OK: Grand Total = 182827")


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_EXCEL
    seed(path)
