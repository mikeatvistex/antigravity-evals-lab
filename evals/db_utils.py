"""Database helper: connects to Exercise 1's price_opt.db or seeds a sample DB."""

from __future__ import annotations

import hashlib
import pathlib
import sqlite3

_SAMPLE_SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    material_id       TEXT PRIMARY KEY,
    name              TEXT NOT NULL,
    uom               TEXT NOT NULL,
    currency          TEXT NOT NULL,
    base_cost_cents   INTEGER NOT NULL,
    list_price_cents  INTEGER NOT NULL,
    true_ped          REAL NOT NULL,
    revenue_class     TEXT,
    margin_class      TEXT
);
CREATE TABLE IF NOT EXISTS customers (
    customer_id        TEXT PRIMARY KEY,
    name               TEXT NOT NULL,
    discount_percent   REAL NOT NULL,
    sensitivity_class  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS competitor_prices (
    material_id             TEXT PRIMARY KEY REFERENCES products (material_id),
    competitor_name         TEXT NOT NULL,
    last_net_price_cents    INTEGER NOT NULL,
    competitor_price_cents  INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS margin_constraints (
    margin_class    TEXT PRIMARY KEY,
    min_margin_pct  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS revenue_constraints (
    revenue_class   TEXT PRIMARY KEY,
    min_growth_pct  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS competitor_constraints (
    margin_class   TEXT NOT NULL,
    revenue_class  TEXT NOT NULL,
    delta_pct      REAL NOT NULL,
    PRIMARY KEY (margin_class, revenue_class)
);
CREATE TABLE IF NOT EXISTS constraint_priorities (
    constraint_name  TEXT PRIMARY KEY,
    priority         INTEGER NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS orders (
    order_id     TEXT PRIMARY KEY,
    order_date   TEXT NOT NULL,
    customer_id  TEXT NOT NULL REFERENCES customers (customer_id)
);
CREATE TABLE IF NOT EXISTS order_lines (
    line_id                INTEGER PRIMARY KEY,
    order_id               TEXT NOT NULL REFERENCES orders (order_id),
    line_number            INTEGER NOT NULL,
    material_id            TEXT NOT NULL REFERENCES products (material_id),
    qty                    INTEGER NOT NULL,
    uom                    TEXT NOT NULL,
    currency               TEXT NOT NULL,
    unit_cost_cents        INTEGER NOT NULL,
    list_price_cents       INTEGER NOT NULL,
    discount_amount_cents  INTEGER NOT NULL,
    net_sale_amount_cents  INTEGER NOT NULL,
    cogs_cents             INTEGER NOT NULL,
    cts_cents              INTEGER NOT NULL
);
"""

_SEMANTIC_VIEWS = """
DROP VIEW IF EXISTS v_governed_sales;
CREATE VIEW v_governed_sales AS
SELECT
    ol.line_id,
    ol.order_id,
    o.order_date,
    substr(o.order_date, 1, 4) AS order_year,
    substr(o.order_date, 1, 7) AS order_month,
    o.customer_id,
    c.name AS customer_name,
    c.sensitivity_class,
    c.discount_percent AS customer_discount_percent,
    ol.material_id,
    p.name AS product_name,
    ol.uom,
    p.margin_class,
    p.revenue_class,
    p.true_ped,
    ol.qty,
    ol.unit_cost_cents,
    ol.list_price_cents,
    ol.discount_amount_cents,
    ol.net_sale_amount_cents,
    ol.cogs_cents,
    ol.cts_cents,
    (ol.net_sale_amount_cents - ol.cogs_cents) AS gross_margin_cents,
    (ol.net_sale_amount_cents - ol.cogs_cents - ol.cts_cents) AS net_margin_cents
FROM order_lines ol
JOIN orders o ON o.order_id = ol.order_id
JOIN products p ON p.material_id = ol.material_id
JOIN customers c ON c.customer_id = o.customer_id;

DROP VIEW IF EXISTS v_product_governed_constraints;
CREATE VIEW v_product_governed_constraints AS
WITH y2_econ AS (
    SELECT
        ol.material_id,
        SUM(ol.qty) AS y2_qty,
        SUM(ol.net_sale_amount_cents) AS y2_net_rev_cents,
        SUM(ol.cogs_cents) AS y2_cogs_cents,
        SUM(ol.cts_cents) AS y2_cts_cents,
        (SUM(ol.net_sale_amount_cents) / SUM(ol.qty)) AS y2_avg_net_cents,
        (SUM(ol.cogs_cents) / SUM(ol.qty)) AS y2_avg_cost_cents,
        (SUM(ol.cts_cents) / SUM(ol.qty)) AS y2_avg_cts_unit_cents,
        ((SUM(ol.cogs_cents) + SUM(ol.cts_cents)) / SUM(ol.qty)) AS y2_unit_total_cost_cents
    FROM order_lines ol
    JOIN orders o ON o.order_id = ol.order_id
    WHERE o.order_date LIKE '2026-%'
    GROUP BY ol.material_id
)
SELECT
    p.material_id,
    p.name AS product_name,
    p.uom,
    p.margin_class,
    p.revenue_class,
    p.true_ped,
    y2.y2_qty,
    y2.y2_net_rev_cents,
    y2.y2_avg_net_cents,
    y2.y2_avg_cost_cents,
    y2.y2_avg_cts_unit_cents,
    y2.y2_unit_total_cost_cents,
    cp.competitor_price_cents,
    cc.delta_pct AS p1_comp_delta_pct,
    CAST(ROUND(cp.competitor_price_cents * (1.0 + cc.delta_pct / 100.0)) AS INTEGER) AS p1_comp_cap_cents,
    mc.min_margin_pct AS p2_min_margin_pct,
    CAST(ROUND(y2.y2_unit_total_cost_cents / (1.0 - mc.min_margin_pct / 100.0) + 0.4999) AS INTEGER) AS p2_margin_floor_cents,
    CASE
        WHEN CAST(ROUND(y2.y2_unit_total_cost_cents / (1.0 - mc.min_margin_pct / 100.0) + 0.4999) AS INTEGER)
           > CAST(ROUND(cp.competitor_price_cents * (1.0 + cc.delta_pct / 100.0)) AS INTEGER)
        THEN 1 ELSE 0
    END AS p1_overrides_p2,
    CASE
        WHEN CAST(ROUND(cp.competitor_price_cents * (1.0 + cc.delta_pct / 100.0)) AS INTEGER)
           < y2.y2_unit_total_cost_cents
        THEN 1 ELSE 0
    END AS underwater_at_p1,
    CASE
        WHEN cp.competitor_price_cents < y2.y2_unit_total_cost_cents
        THEN 1 ELSE 0
    END AS competitor_below_cost
FROM products p
JOIN y2_econ y2 ON y2.material_id = p.material_id
JOIN competitor_prices cp ON cp.material_id = p.material_id
JOIN margin_constraints mc ON mc.margin_class = p.margin_class
JOIN competitor_constraints cc
  ON cc.margin_class = p.margin_class AND cc.revenue_class = p.revenue_class;
"""


def ensure_eval_db(db_path: str | pathlib.Path) -> pathlib.Path:
    """Ensure `db_path` exists and has governed semantic views installed.

    If the database does not exist yet, seeds a small deterministic Price Optimization
    sample DB (with both feasible and underwater-at-P1 SKUs) so standalone tests work.
    """
    path = pathlib.Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    existed = path.exists() and path.stat().st_size > 0

    conn = sqlite3.connect(path)
    try:
        if not existed:
            conn.executescript(_SAMPLE_SCHEMA)
            with conn:
                conn.executemany(
                    "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [
                        ("P-00001", "Kinetix Magnetic Gasket Series-X", "CS", "USD", 7600, 9917, -1.21, "High", "Standard"),
                        ("P-00002", "Hyperion Ceramic Regulator Series-A", "BX", "USD", 8000, 9530, -1.16, "Low", "Value"),
                        ("P-00003", "Zero-Leak Tri-Clamp Filter Ultra", "CS", "USD", 9100, 12444, -1.23, "Very High", "Premium"),
                    ],
                )
                conn.executemany(
                    "INSERT INTO customers VALUES (?, ?, ?, ?)",
                    [
                        ("C-000001", "Ironwood Southwest Mechatronics Corp.", 6.0, "Loyal Customer"),
                        ("C-000002", "Apex Tri-State Avionics Inc.", 7.0, "Watchful Customer"),
                        ("C-000003", "Lakefront Gulf BioSystems B.V.", 7.5, "Fast Reactive Customer"),
                    ],
                )
                # P-00002 has competitor $75.62 below 2026 Cost+CTS ($85.66) -> underwater_at_p1 = 1
                conn.executemany(
                    "INSERT INTO competitor_prices VALUES (?, ?, ?, ?)",
                    [
                        ("P-00001", "Primary Competitor", 9474, 10289),
                        ("P-00002", "Primary Competitor", 9142, 7562),
                        ("P-00003", "Primary Competitor", 11800, 12100),
                    ],
                )
                conn.executemany(
                    "INSERT INTO margin_constraints VALUES (?, ?)",
                    [("Premium", 25.0), ("Superior", 20.0), ("Luxury", 15.0), ("Standard", 10.0), ("Value", 8.0)],
                )
                conn.executemany(
                    "INSERT INTO revenue_constraints VALUES (?, ?)",
                    [("Very High", 5.0), ("High", 5.0), ("Average", 5.0), ("Medium", 5.0), ("Low", 5.0)],
                )
                comp_map = {"Premium": -1.0, "Superior": -2.0, "Luxury": -3.0, "Standard": 4.0, "Value": 5.0}
                conn.executemany(
                    "INSERT INTO competitor_constraints VALUES (?, ?, ?)",
                    [(m, r, d) for m, d in comp_map.items() for r in ("Very High", "High", "Average", "Medium", "Low")],
                )
                conn.executemany(
                    "INSERT INTO constraint_priorities VALUES (?, ?)",
                    [("Competitor Constraint", 1), ("Margin Constraints", 2), ("Revenue Constraints", 3)],
                )
                conn.executemany(
                    "INSERT INTO orders VALUES (?, ?, ?)",
                    [
                        ("O-0000001", "2025-03-15", "C-000001"),
                        ("O-0000002", "2025-08-20", "C-000002"),
                        ("O-0000003", "2026-04-10", "C-000001"),
                        ("O-0000004", "2026-09-18", "C-000002"),
                        ("O-0000005", "2026-11-05", "C-000003"),
                    ],
                )
                lines = [
                    # line_id, order_id, line_num, mat, qty, uom, curr, cost, list, disc, net, cogs, cts
                    (1, "O-0000001", 1, "P-00001", 100, "CS", "USD", 7600, 9900, 59400, 930600, 760000, 22950),
                    (2, "O-0000002", 1, "P-00002", 50, "BX", "USD", 8000, 9500, 33250, 441750, 400000, 12150),
                    (3, "O-0000002", 2, "P-00003", 40, "CS", "USD", 9100, 12400, 34720, 461280, 364000, 11070),
                    (4, "O-0000003", 1, "P-00001", 120, "CS", "USD", 7907, 10080, 72576, 1137024, 948840, 28615),
                    (5, "O-0000004", 1, "P-00002", 60, "BX", "USD", 8310, 9830, 41286, 548514, 498600, 15108),
                    (6, "O-0000005", 1, "P-00003", 50, "CS", "USD", 9500, 12700, 47625, 587375, 475000, 14400),
                ]
                conn.executemany(
                    "INSERT INTO order_lines VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    lines,
                )
        conn.executescript(_SEMANTIC_VIEWS)
        conn.commit()
    finally:
        conn.close()
    return path


def compute_db_fingerprint(db_path: str | pathlib.Path) -> str:
    """Return a fast 16-char deterministic fingerprint of the database state for audit logs."""
    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM products),
                (SELECT COUNT(*) FROM customers),
                (SELECT COUNT(*) FROM orders),
                (SELECT COUNT(*) FROM order_lines),
                (SELECT COALESCE(SUM(net_sale_amount_cents), 0) FROM order_lines),
                (SELECT COALESCE(SUM(cts_cents), 0) FROM order_lines)
            """
        ).fetchone()
    finally:
        conn.close()
    payload = "|".join(str(x) for x in row).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]
