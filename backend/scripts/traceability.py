"""Check the engineering matrix against the running code, without querying data."""

import re
from html import escape
from pathlib import Path
from tempfile import gettempdir

from app import models  # noqa: F401 — register mapped tables
from app.database.base import Base
from app.main import app

ROOT = Path(__file__).resolve().parents[2]


def matrix(source, operations, tables):
    rows = []
    seen = set()
    for line in source.splitlines():
        if not line.startswith("| FR"):
            continue
        row = [field.strip() for field in line.strip("|").split("|")]
        key, outcome, operation, table, test = row
        if not re.fullmatch(r"FR[0-9]+", key) or key in seen or not outcome:
            raise ValueError(f"Invalid or duplicate requirement {key}")
        seen.add(key)
        method, path = operation.split()
        if (method, "/api/v1" + path) not in operations:
            raise ValueError(f"{key}: missing operation {operation}")
        if table not in tables:
            raise ValueError(f"{key}: unmapped table {table}")
        if not re.fullmatch(r"test_\w+", test) or not (
            ROOT / "backend/tests" / f"{test}.py"
        ).is_file():
            raise ValueError(f"{key}: unknown test module {test}")
        rows.append(row)
    if not rows:
        raise ValueError("Empty requirements matrix")
    return rows


def section(title, headings, rows):
    header = "".join(f"<th>{escape(h)}</th>" for h in headings)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return (
        f"<section><h2>{title} · {len(rows)}</h2><div><table>"
        f"<thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div></section>"
    )


def main():
    paths = app.openapi()["paths"]
    operations = {
        (method.upper(), path): spec
        for path, methods in paths.items()
        for method, spec in methods.items()
        if method in {"get", "post", "put", "patch", "delete", "head", "options", "trace"}
    }
    tables = {t.name: t for t in Base.metadata.tables.values()}
    source = (ROOT / "docs/ENGINEERING.md").read_text(encoding="utf-8-sig")
    requirements = matrix(source, operations, tables)
    endpoints = [
        [method, path, spec.get("summary", ""), ", ".join(spec["responses"])]
        for (method, path), spec in sorted(operations.items(), key=lambda x: x[0][1])
    ]
    schema = [
        [
            name,
            ", ".join(c.name for c in table.columns),
            ", ".join(sorted(f"{fk.parent.name} → {fk.target_fullname}"
                             for fk in table.foreign_keys)),
        ]
        for name, table in sorted(tables.items())
    ]
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dispatch AI | Engineering reference</title>
<style>
body{margin:4vw auto;width:92%;max-width:1200px;color:#163344;background:#f3f7f8;
font:16px/1.55 system-ui}h1,h2{letter-spacing:-.03em}h2{margin-top:2em}
input{padding:14px;width:min(90%,500px);font:inherit;border:1px solid #739398;border-radius:8px}
div{overflow:auto}table{border-collapse:collapse;background:white;width:100%;font-size:14px}
th,td{text-align:left;padding:12px;vertical-align:top;border-bottom:1px solid #d8e5e6}
th{background:#124957;color:white}td:first-child{font-weight:bold;color:#096960}
td{overflow-wrap:anywhere}tr:hover{background:#e5f7ef}section{min-width:0}
@media print{input{display:none}tr{break-inside:avoid}div{overflow:visible}table{font-size:9pt}}
</style><body><h1>Dispatch AI · Engineering reference</h1>
<p>Generated from the handbook, FastAPI and SQLAlchemy. Status codes are documented
responses. References alone do not prove test success.</p>
<input type="search" aria-label="Filter all tables" placeholder="Search FR06, trips, driver_id…">
<output aria-live="polite"></output>"""
    page += section("Requirements", ["ID", "Outcome", "Operation under /api/v1",
                                     "Table", "Test module"], requirements)
    page += section("API", ["Method", "Path", "Action", "Responses"], endpoints)
    page += section("Database", ["Table", "Columns", "Foreign keys"], schema)
    page += """<script>
const search = document.querySelector('input')
search.oninput = () => {
  let count = 0
  for (const row of document.querySelectorAll('tbody tr')) {
    row.hidden = !row.textContent.toLowerCase().includes(search.value.trim().toLowerCase())
    if (!row.hidden) count++
  }
  document.querySelector('output').textContent = '  ' + count + ' matching rows'
}
</script></body></html>"""
    destination = Path(gettempdir()) / "engineering.html"
    destination.write_text(page, encoding="utf-8")
    print(len(requirements), "requirements,", len(endpoints), "operations,",
          len(schema), "tables", destination)


if __name__ == "__main__":
    main()
