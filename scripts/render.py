"""data(숫자) + content(AI 글) → 모바일용 PDF 브리핑.

사용: python3 scripts/render.py 2026-12-05 [--data DIR] [--content DIR] [--out DIR]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parent.parent

# ── 디자인 ──
W, H = 420, 747          # 세로형(9:16) — 폰 화면 폭에 맞춰 글씨가 크게 보이도록
M = 20                   # 좌우 여백
NAVY = HexColor("#0F1B2D")
INK = HexColor("#1F2937")
SUB = HexColor("#6B7280")
LINE = HexColor("#E5E7EB")
CARD = HexColor("#F6F7F9")
ACCENT = HexColor("#2F6FEB")
UP = HexColor("#D93B3B")     # 한국식: 상승 빨강
DOWN = HexColor("#2F6FEB")   # 하락 파랑
FLAT = HexColor("#6B7280")

FONT_DIRS = ["/usr/share/fonts/truetype/nanum", str(ROOT / "fonts")]


def register_fonts() -> None:
    for d in FONT_DIRS:
        reg, bold = Path(d) / "NanumGothic.ttf", Path(d) / "NanumGothicBold.ttf"
        if reg.exists() and bold.exists():
            pdfmetrics.registerFont(TTFont("KR", str(reg)))
            pdfmetrics.registerFont(TTFont("KRB", str(bold)))
            return
    raise SystemExit("나눔고딕 폰트를 찾을 수 없습니다 (apt install fonts-nanum)")


def style(size=11, bold=False, color=INK, leading=None, align=0) -> ParagraphStyle:
    return ParagraphStyle("s", fontName="KRB" if bold else "KR", fontSize=size,
                          leading=leading or size * 1.5, textColor=color,
                          wordWrap="CJK", alignment=align)


def color_for(v) -> HexColor:
    if v is None or abs(v) < 1e-9:
        return FLAT
    return UP if v > 0 else DOWN


def arrow(v) -> str:
    if v is None or abs(v) < 1e-9:
        return "-"
    return "▲" if v > 0 else "▼"


def fpct_short(v) -> str:
    """좁은 칸용: 1,000% 이상은 '배'로 표시."""
    if v is None:
        return "-"
    if v >= 1000:
        return f"{v / 100 + 1:,.0f}배"
    if abs(v) >= 100:
        return f"{v:+.0f}%"
    return fpct(v)


def fnum(v, nd=2) -> str:
    return "-" if v is None else f"{v:,.{nd}f}"


def fpct(v) -> str:
    if v is None:
        return "-"
    return "0.00%" if abs(v) < 0.005 else f"{v:+.2f}%"


class Doc:
    def __init__(self, path: Path, date: str, kind: str, sample: bool = False):
        self.sample = sample
        self.c = Canvas(str(path), pagesize=(W, H))
        self.c.setTitle(f"미 증시 모닝 브리핑 {date}")
        self.date, self.kind = date, kind
        self.page = 0
        self.title = ""
        self.y = H

    # ── 페이지 ──
    def new_page(self, title: str, subtitle: str = "") -> None:
        if self.page:
            self.footer()
            self.c.showPage()
        self.page += 1
        self.title = title
        c = self.c
        c.setFillColor(NAVY)
        c.rect(0, H - 92, W, 92, stroke=0, fill=1)
        c.setFillColor(HexColor("#9DB4D6"))
        c.setFont("KR", 10)
        c.drawString(M, H - 32, f"{self.date} · {'주간 프리뷰' if self.kind == 'weekly' else '모닝 브리핑'}")
        c.setFillColor(white)
        c.setFont("KRB", 22)
        c.drawString(M, H - 64, title)
        if subtitle:
            c.setFont("KR", 10)
            c.setFillColor(HexColor("#C7D2E3"))
            c.drawRightString(W - M, H - 64, subtitle)
        if self.sample:
            c.setFillColor(UP)
            c.roundRect(W - M - 108, H - 40, 108, 20, 6, stroke=0, fill=1)
            c.setFillColor(white)
            c.setFont("KRB", 10)
            c.drawCentredString(W - M - 54, H - 34, "샘플 · 예시 데이터")
        self.y = H - 116

    def footer(self) -> None:
        c = self.c
        c.setStrokeColor(LINE)
        c.line(M, 40, W - M, 40)
        c.setFont("KR", 8)
        c.setFillColor(SUB)
        c.drawString(M, 26, "자동 생성 자료 · 투자 권유가 아닙니다 · 숫자는 전일 종가 기준")
        c.drawRightString(W - M, 26, str(self.page))

    def ensure(self, h: float) -> None:
        if self.y - h < 56:
            self.new_page(self.title.replace(" (계속)", "") + " (계속)")

    def save(self) -> None:
        self.footer()
        self.c.save()

    # ── 블록 ──
    def para(self, text: str, st: ParagraphStyle, x=M, w=W - 2 * M, gap=6, draw=True) -> float:
        p = Paragraph(text, st)
        _, h = p.wrap(w, H)
        if draw:
            self.ensure(h)
            p.drawOn(self.c, x, self.y - h)
            self.y -= h + gap
        return h

    def section(self, text: str) -> None:
        self.ensure(40)
        c = self.c
        c.setFillColor(ACCENT)
        c.rect(M, self.y - 15, 4, 16, stroke=0, fill=1)
        c.setFillColor(INK)
        c.setFont("KRB", 14)
        c.drawString(M + 12, self.y - 13, text)
        self.y -= 28

    def card(self, x, y_top, w, h, fill=CARD) -> None:
        self.c.setFillColor(fill)
        self.c.roundRect(x, y_top - h, w, h, 10, stroke=0, fill=1)

    def spark(self, x, y, w, h, vals, col) -> None:
        vals = [v for v in (vals or []) if v is not None]
        if len(vals) < 2:
            return
        lo, hi = min(vals), max(vals)
        rng = (hi - lo) or 1
        pts = [(x + i * w / (len(vals) - 1), y + (v - lo) / rng * h) for i, v in enumerate(vals)]
        c = self.c
        c.setStrokeColor(col)
        c.setLineWidth(1.4)
        path = c.beginPath()
        path.moveTo(*pts[0])
        for p in pts[1:]:
            path.lineTo(*p)
        c.drawPath(path, stroke=1, fill=0)

    def metric_card(self, x, y_top, w, h, label, value, chg_text, chg_val, spark=None, sub="") -> None:
        self.card(x, y_top, w, h)
        c = self.c
        c.setFillColor(SUB)
        c.setFont("KR", 10)
        c.drawString(x + 12, y_top - 20, label)
        c.setFillColor(INK)
        c.setFont("KRB", 19)
        c.drawString(x + 12, y_top - 45, value)
        c.setFillColor(color_for(chg_val))
        c.setFont("KRB", 11)
        c.drawString(x + 12, y_top - 63, f"{arrow(chg_val)} {chg_text}")
        if sub:
            c.setFillColor(SUB)
            c.setFont("KR", 8.5)
            c.drawString(x + 12, y_top - h + 10, sub)
        if spark:
            self.spark(x + w - 62, y_top - 62, 50, 26, spark, color_for(chg_val))


# ───────────────────────── 페이지 구성 ─────────────────────────
def page_cover(d: Doc, data: dict, ct: dict) -> None:
    d.new_page("미 증시 모닝 브리핑" if d.kind == "daily" else "이번 주 미 증시 프리뷰")
    d.section("오늘의 한 줄")
    d.para(escape(ct.get("ai_comment", "")), style(18, True, leading=27), gap=4)
    d.para("AI 코멘트", style(9, color=SUB), gap=14)

    q = ct.get("quote")
    if q:
        txt = (f"“{escape(q.get('text_ko', ''))}”"
               f"<br/><font size=9 color='#6B7280'>{escape(q.get('text_en', ''))}</font>")
        meta = f"— {escape(q.get('speaker', ''))}, {escape(q.get('role', ''))} · {escape(q.get('source', ''))} ({escape(q.get('date', ''))})"
        h1 = d.para(txt, style(12, leading=19), w=W - 2 * M - 32, draw=False)
        h2 = d.para(meta, style(9, color=SUB), w=W - 2 * M - 32, draw=False)
        h = h1 + h2 + 36
        d.ensure(h)
        d.card(M, d.y, W - 2 * M, h, HexColor("#EEF3FD"))
        top = d.y
        d.y -= 14
        d.para(txt, style(12, leading=19), x=M + 16, w=W - 2 * M - 32)
        d.para(meta, style(9, color=SUB), x=M + 16, w=W - 2 * M - 32)
        d.y = top - h - 16

    d.section("3줄 요약")
    for line in [l for l in ct.get("kakao_text", "").split("\n") if l.strip()]:
        d.para("• " + escape(line.strip().lstrip("•-· ")), style(12, leading=19), gap=4)
    d.y -= 10

    d.section("주요 지수")
    items = list(data.get("indices", {}).values())[:4]
    cw = (W - 2 * M - 12) / 2
    for i, it in enumerate(items):
        x = M + (i % 2) * (cw + 12)
        if i % 2 == 0 and i:
            d.y -= 92
        d.ensure(84)
        d.metric_card(x, d.y, cw, 84, it["name"], fnum(it["last"]), fpct(it["change_pct"]),
                      it["change_pct"], it.get("spark"))
    d.y -= 100


def page_market(d: Doc, data: dict, ct: dict) -> None:
    d.new_page("미 증시", "전일 종가 기준")
    if d.kind == "weekly" and ct.get("weekly"):
        d.section("지난주 정리")
        d.para(escape(ct["weekly"].get("last_week_review", "")), style(12, leading=20), gap=12)
        d.section("지수 주간 등락")
        for it in data.get("indices", {}).values():
            d.ensure(30)
            c = d.c
            c.setFont("KR", 12)
            c.setFillColor(INK)
            c.drawString(M, d.y - 16, it["name"])
            c.drawRightString(W - M - 110, d.y - 16, fnum(it["last"]))
            c.setFillColor(color_for(it.get("week_change_pct")))
            c.setFont("KRB", 12)
            c.drawRightString(W - M, d.y - 16, f"주간 {fpct(it.get('week_change_pct'))}")
            c.setStrokeColor(LINE)
            c.line(M, d.y - 26, W - M, d.y - 26)
            d.y -= 32
        d.y -= 10
    else:
        d.section("어제 장 흐름")
        d.para(escape(ct.get("market_summary", "")), style(12, leading=20), gap=14)

    d.section("주요 뉴스")
    for i, n in enumerate(ct.get("news", []), 1):
        title = f"<b>{i}. {escape(n.get('title_ko', ''))}</b>"
        body = escape(n.get("summary_ko", ""))
        src = f"<font color='#6B7280' size=9>{escape(n.get('source', ''))}</font>"
        if n.get("url"):
            src = f"<a href='{escape(n['url'])}' color='#2F6FEB'>{escape(n.get('source', ''))} 기사 보기 →</a>"
        h = d.para(title, style(12.5, True, leading=19), draw=False) + \
            d.para(body, style(11, leading=18, color=HexColor('#374151')), draw=False) + 34
        d.ensure(h)
        d.para(title, style(12.5, True, leading=19), gap=3)
        d.para(body, style(11, leading=18, color=HexColor("#374151")), gap=2)
        d.para(src, style(9, color=SUB), gap=8)
        d.c.setStrokeColor(LINE)
        d.c.line(M, d.y + 2, W - M, d.y + 2)
        d.y -= 10


def page_indicators(d: Doc, data: dict, ct: dict) -> None:
    d.new_page("시장 지표", "금리 · 달러 · 공포지수")
    notes = ct.get("indicator_today", {})
    for key, it in data.get("indicators", {}).items():
        is_yield = key.startswith("US")
        value = f"{it['last']:.2f}{it.get('unit', '')}"
        if is_yield:
            bp = it.get("change_bp", round(it.get("change", 0) * 100, 1))
            chg_text, chg_val = f"{bp:+.1f}bp", bp
        else:
            chg_text, chg_val = fpct(it.get("change_pct")), it.get("change_pct")
        explain = escape(it.get("explain", ""))
        note = escape(notes.get(key, ""))
        h_ex = d.para(f"<b>쉽게 말해</b>  {explain}", style(10.5, leading=16, color=HexColor('#374151')), w=W - 2 * M - 24, draw=False)
        h_note = d.para(f"<b>오늘은</b> {note}", style(10.5, leading=16), w=W - 2 * M - 24, draw=False) if note else 0
        h = 62 + h_ex + h_note + 8
        d.ensure(h + 10)
        top = d.y
        d.card(M, top, W - 2 * M, h)
        c = d.c
        c.setFillColor(SUB)
        c.setFont("KR", 10.5)
        c.drawString(M + 12, top - 20, it["name"])
        c.setFillColor(INK)
        c.setFont("KRB", 22)
        c.drawString(M + 12, top - 45, value)
        c.setFillColor(color_for(chg_val))
        c.setFont("KRB", 12)
        c.drawString(M + 120, top - 45, f"{arrow(chg_val)} {chg_text}")
        d.spark(W - M - 100, top - 48, 86, 30, it.get("spark"), color_for(chg_val))
        d.y = top - 56
        # 설명 문장은 줄바꿈을 위해 Paragraph 로
        p_ex = Paragraph(f"<b>쉽게 말해</b>  {explain}", style(10.5, leading=16, color=HexColor("#374151")))
        _, hh = p_ex.wrap(W - 2 * M - 24, H)
        p_ex.drawOn(c, M + 12, d.y - hh)
        d.y -= hh + 4
        if note:
            p_n = Paragraph(f"<b>오늘은</b> {note}", style(10.5, leading=16))
            _, hn = p_n.wrap(W - 2 * M - 24, H)
            p_n.drawOn(c, M + 12, d.y - hn)
        d.y = top - h - 8


def page_fx(d: Doc, data: dict, ct: dict) -> None:
    d.new_page("환율", "한국시간 수집 시점")
    items = list(data.get("fx", {}).values())
    for it in items:
        d.ensure(96)
        d.metric_card(M, d.y, W - 2 * M, 88, it["name"], f"{fnum(it['last'])} {it.get('unit', '')}",
                      f"{it['change']:+,.2f} ({fpct(it.get('change_pct'))})", it.get("change_pct"),
                      it.get("spark"), sub=f"1개월 {fpct(it.get('month_change_pct'))}")
        d.y -= 100
    d.para("※ 원/달러가 오르면(▲) 원화 가치가 내려간 것 = 달러가 비싸진 것", style(9.5, color=SUB), gap=14)
    if ct.get("fx_comment"):
        d.section("한 줄 해석")
        d.para(escape(ct["fx_comment"]), style(12, leading=20))


def ma_trend(s: dict) -> tuple[str, HexColor] | None:
    m5, m20, m60 = s.get("ma5"), s.get("ma20"), s.get("ma60")
    if None in (m5, m20, m60):
        return None
    if m5 > m20 > m60:
        return "정배열 · 상승 추세", UP
    if m5 < m20 < m60:
        return "역배열 · 하락 추세", DOWN
    return "혼조 · 방향 탐색", FLAT


def page_stocks(d: Doc, data: dict, ct: dict) -> None:
    d.new_page("관심 · 보유 종목", "전일 종가 기준")
    d.para("이동평균선 = 최근 N거래일 종가의 평균. 주가가 선보다 <font color='#D93B3B'>위</font>면 그 기간 흐름이 강하고, "
           "<font color='#2F6FEB'>아래</font>면 약하다는 뜻. %는 주가와 선의 거리. "
           "기간별 등락은 주가 기준(배당 제외), '전체'는 상장(데이터 시작) 이후.", style(9.5, color=SUB, leading=14), gap=10)
    notes = ct.get("stock_notes", {})
    holdings = set(data.get("holdings", []))
    inner = W - 2 * M - 24
    for t, s in data.get("stocks", {}).items():
        note = escape(notes.get(t, ""))
        h_note = d.para(note, style(10.5, leading=16, color=HexColor('#374151')), w=inner, draw=False) if note else 0
        h = 142 + h_note
        d.ensure(h + 10)
        top = d.y
        d.card(M, top, W - 2 * M, h)
        c = d.c
        c.setFillColor(INK)
        c.setFont("KRB", 16)
        c.drawString(M + 12, top - 26, t)
        if t in holdings:
            c.setFont("KR", 8.5)
            c.setFillColor(ACCENT)
            c.drawString(M + 14 + c.stringWidth(t, "KRB", 16) + 4, top - 25, "보유")
        c.setFillColor(INK)
        c.setFont("KR", 13)
        c.drawString(M + 110, top - 26, f"${fnum(s['last'])}")
        c.setFillColor(color_for(s.get("change_pct")))
        c.setFont("KRB", 13)
        c.drawString(M + 200, top - 26, f"{arrow(s.get('change_pct'))} {fpct(s.get('change_pct'))}")
        # 기간별 등락 5칸
        periods = (("1주", "week_change_pct"), ("1개월", "month_change_pct"), ("3개월", "m3_change_pct"),
                   ("1년", "y1_change_pct"), ("3년", "y3_change_pct"), ("전체", "all_change_pct"))
        pw = inner / 6
        for i, (lab, k) in enumerate(periods):
            x = M + 12 + i * pw
            v = s.get(k)
            c.setFillColor(SUB)
            c.setFont("KR", 8.5)
            if k == "all_change_pct" and s.get("all_since"):
                lab = f"전체({s['all_since'][:4]}~)"
            c.drawCentredString(x + pw / 2, top - 64, lab)
            c.setFillColor(color_for(v))
            c.setFont("KRB", 10.5)
            c.drawCentredString(x + pw / 2, top - 79, fpct_short(v))
        c.setStrokeColor(LINE)
        c.line(M + 12, top - 88, W - M - 12, top - 88)
        d.spark(W - M - 80, top - 46, 66, 24, s.get("spark"), color_for(s.get("change_pct")))
        tr = ma_trend(s)
        if tr:
            c.setFillColor(tr[1])
            c.setFont("KRB", 9)
            c.drawString(M + 12, top - 44, tr[0])
        # 이동평균선 3칸
        cw = inner / 3
        for i, n in enumerate((5, 20, 60)):
            x = M + 12 + i * cw
            ma = s.get(f"ma{n}")
            c.setFillColor(white)
            c.roundRect(x, top - 132, cw - 6, 38, 6, stroke=0, fill=1)
            c.setFillColor(SUB)
            c.setFont("KR", 8.5)
            c.drawString(x + 8, top - 107, f"{n}일선")
            if ma is None:
                c.drawString(x + 8, top - 124, "데이터 부족")
                continue
            gap = (s["last"] / ma - 1) * 100
            c.setFillColor(INK)
            c.setFont("KRB", 10.5)
            c.drawString(x + 8, top - 124, f"${fnum(ma)}")
            c.setFillColor(color_for(gap))
            c.setFont("KRB", 9)
            c.drawRightString(x + cw - 12, top - 107, f"{'위' if gap > 0 else '아래'} {gap:+.1f}%")
        if note:
            p = Paragraph(note, style(10.5, leading=16, color=HexColor("#374151")))
            _, hh = p.wrap(inner, H)
            p.drawOn(c, M + 12, top - 138 - hh)
        d.y = top - h - 10


def page_calendar(d: Doc, data: dict, ct: dict) -> None:
    d.new_page("경제 일정", "시간은 한국시간(KST)")

    def rows(items, key_time):
        if not items:
            d.para("예정된 주요 일정이 없습니다.", style(11, color=SUB), gap=12)
            return
        for e in items:
            left = escape(e.get(key_time, ""))
            body = f"<b>{escape(e.get('title_ko', ''))}</b>"
            if e.get("why"):
                body += f"<br/><font size=10 color='#4B5563'>{escape(e['why'])}</font>"
            p = Paragraph(body, style(12, leading=18))
            _, h = p.wrap(W - 2 * M - 92, H)
            d.ensure(h + 14)
            d.c.setFillColor(ACCENT)
            d.c.setFont("KRB", 11)
            d.c.drawString(M, d.y - 14, left)
            p.drawOn(d.c, M + 92, d.y - h)
            d.y -= h + 8
            d.c.setStrokeColor(LINE)
            d.c.line(M, d.y, W - M, d.y)
            d.y -= 8
        d.y -= 8

    if d.kind == "weekly" and ct.get("weekly"):
        d.section("이번 주 관전 포인트")
        d.para(escape(ct["weekly"].get("week_ahead", "")), style(12, leading=20), gap=12)
        earn = ct["weekly"].get("earnings") or []
        if earn:
            d.section("이번 주 실적 발표")
            rows([{"date": e.get("date", ""), "title_ko": f"{e.get('name', '')} ({e.get('ticker', '')})",
                   "why": e.get("note", "")} for e in earn], "date")
    else:
        d.section("오늘 밤 일정")
        rows(ct.get("calendar_today", []), "time")
    d.section("이번 주 · 이번 달 주요 일정")
    rows(ct.get("calendar_month", []), "date")


def page_sources(d: Doc, data: dict, ct: dict) -> None:
    d.ensure(140)
    d.y -= 6
    d.section("자료 출처")
    d.para("시세: Yahoo Finance · 금리: 미 재무부(U.S. Treasury) · 일정: Forex Factory · "
           "뉴스: CNBC, MarketWatch, WSJ, Google News · 글: Claude(AI) 작성", style(9.5, color=SUB, leading=15))
    if data.get("errors"):
        d.para("수집 중 일부 항목 누락: " + escape(", ".join(data["errors"][:6])), style(8.5, color=SUB))


def render(date: str, data_dir: Path, content_dir: Path, out_dir: Path) -> Path:
    register_fonts()
    data = json.loads((data_dir / f"{date}.json").read_text(encoding="utf-8"))
    ct = json.loads((content_dir / f"{date}.json").read_text(encoding="utf-8"))
    kind = ct.get("brief_type") or data.get("brief_type", "daily")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{date}.pdf"
    d = Doc(out, date, kind, sample=bool(data.get("sample")))
    page_cover(d, data, ct)
    page_market(d, data, ct)
    page_indicators(d, data, ct)
    page_fx(d, data, ct)
    page_stocks(d, data, ct)
    page_calendar(d, data, ct)
    page_sources(d, data, ct)
    d.save()
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("date")
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--content", default=str(ROOT / "content"))
    ap.add_argument("--out", default=str(ROOT / "docs" / "briefs"))
    a = ap.parse_args()
    print(render(a.date, Path(a.data), Path(a.content), Path(a.out)))
