"""PDF를 이미지로 바꿔 휴대폰에서 바로 열리는 웹페이지(docs/briefs/DATE.html)를 만든다.
카톡 인앱 브라우저는 PDF를 다운로드만 하므로, 카톡 버튼은 이 페이지로 연결한다."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
date = sys.argv[1]
briefs = ROOT / "docs" / "briefs"
pdf = briefs / f"{date}.pdf"
img_dir = briefs / date
img_dir.mkdir(parents=True, exist_ok=True)
for old in img_dir.glob("*.jpg"):
    old.unlink()
subprocess.run(["pdftoppm", "-jpeg", "-jpegopt", "quality=88", "-r", "200", str(pdf), str(img_dir / "p")], check=True)
pages = sorted(img_dir.glob("p-*.jpg"), key=lambda p: int(p.stem.split("-")[1]))
imgs = "\n".join(f'<img src="{date}/{p.name}" alt="{i + 1}쪽" loading="{"eager" if i < 2 else "lazy"}">'
                 for i, p in enumerate(pages))
(briefs / f"{date}.html").write_text(f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>미 증시 모닝 브리핑 {date}</title>
<style>body{{margin:0;background:#E9EDF2;font-family:sans-serif}}main{{max-width:600px;margin:0 auto}}
img{{display:block;width:100%;height:auto;margin:0 0 8px;background:#fff}}
footer{{text-align:center;padding:16px 0 28px;font-size:14px}}a{{color:#555}}</style></head>
<body><main>
{imgs}
<footer><a href="{date}.pdf">PDF 파일로 받기</a> · <a href="../index.html">지난 브리핑</a></footer>
</main></body></html>""", encoding="utf-8")
print(f"viewer: {len(pages)} pages")
