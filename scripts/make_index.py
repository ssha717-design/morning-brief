"""docs/index.html — 지난 브리핑 목록 페이지."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
pdfs = sorted((ROOT / "docs" / "briefs").glob("*.pdf"), reverse=True)
items = "\n".join(f'<li><a href="briefs/{p.stem}.html">{p.stem}</a></li>' for p in pdfs)
(ROOT / "docs" / "index.html").write_text(f"""<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>미 증시 모닝 브리핑</title>
<style>body{{font-family:sans-serif;max-width:560px;margin:24px auto;padding:0 16px}}li{{margin:10px 0;font-size:18px}}</style>
<h1>미 증시 모닝 브리핑</h1><ul>{items}</ul></html>""", encoding="utf-8")
