"""디자인 확인용 가짜 데이터 생성 (실제 시세 아님)."""
import json
import random
from pathlib import Path

random.seed(7)
OUT = Path(__file__).parent / "data"
OUT.mkdir(exist_ok=True)


def walk(start, vol, n=22):
    v, out = start, []
    for _ in range(n):
        v *= 1 + random.gauss(0, vol)
        out.append(round(v, 4))
    return out


def q(start, vol, name=None, **extra):
    s = walk(start, vol)
    last, prev = s[-1], s[-2]
    d = {"last": last, "prev": prev, "change": round(last - prev, 4),
         "change_pct": round((last / prev - 1) * 100, 2),
         "week_change_pct": round((last / s[-6] - 1) * 100, 2),
         "month_change_pct": round((last / s[0] - 1) * 100, 2),
         "as_of": "2026-12-04", "spark": s}
    if name:
        d["name"] = name
    d.update(extra)
    return d


def stock(start, vol):
    s = walk(start, vol, 70)
    d = q(s[-23], vol)
    d.update({"last": s[-1], "prev": s[-2], "change": round(s[-1] - s[-2], 4),
              "change_pct": round((s[-1] / s[-2] - 1) * 100, 2),
              "week_change_pct": round((s[-1] / s[-6] - 1) * 100, 2),
              "month_change_pct": round((s[-1] / s[-22] - 1) * 100, 2), "spark": s[-22:]})
    d.update({"m3_change_pct": round(random.gauss(5, 12), 2), "y1_change_pct": round(random.gauss(20, 30), 2),
              "y3_change_pct": round(random.gauss(80, 90), 2),
              "all_change_pct": round(random.choice([850.5, 23500.0, 412000.0, 18750.0]), 2),
              "all_since": random.choice(["1999-01-22", "1980-12-12", "1986-03-13", "2010-06-29"])})
    for n in (5, 20, 60):
        d[f"ma{n}"] = round(sum(s[-n:]) / n, 4)
    return d


def y(start, name, explain):
    s = [round(start + random.gauss(0, 0.03) * i ** 0.5, 3) for i in range(22)]
    return {"last": s[-1], "prev": s[-2], "change": round(s[-1] - s[-2], 3),
            "change_bp": round((s[-1] - s[-2]) * 100, 1), "as_of": "2026-12-04", "spark": s,
            "name": name, "unit": "%", "explain": explain}


for date, kind in (("2026-12-05", "daily"), ("2026-12-07", "weekly")):
    data = {
        "sample": True, "kst_date": date, "brief_type": kind, "generated_at_kst": f"{date} 06:40",
        "indices": {"^GSPC": q(6800, 0.006, "S&P 500"), "^IXIC": q(23500, 0.008, "나스닥"),
                    "^DJI": q(47000, 0.005, "다우존스"), "^SOX": q(7100, 0.015, "필라델피아 반도체")},
        "indicators": {
            "US2Y": y(3.55, "미 국채 2년물 금리", "앞으로 1~2년 기준금리에 대한 시장의 예상. 오르면 '금리 인하가 늦어질 것'으로 본다는 뜻."),
            "US10Y": y(4.12, "미 국채 10년물 금리", "대출·주택담보 금리의 기준. 오르면 성장주(기술주)에 부담, 내리면 우호적."),
            "DXY": q(99.4, 0.003, "달러인덱스", unit="", explain="주요 6개 통화 대비 달러 가치. 오르면 달러 강세 → 원화 약세(환율 상승) 경향."),
            "VIX": q(16.2, 0.05, "VIX (공포지수)", unit="", explain="향후 30일 S&P500 변동성 예상치. 20 아래면 평온, 30 위면 시장 불안이 큼."),
        },
        "fx": {"USDKRW": q(1465, 0.003, "원/달러", unit="원"),
               "JPYKRW": q(945, 0.004, "원/100엔", unit="원"),
               "USDJPY": q(155, 0.004, "엔/달러", unit="엔")},
        "stocks": {t: stock(p0, v) for t, p0, v in (("NVDA", 182, 0.02), ("AAPL", 282, 0.012), ("MSFT", 485, 0.011), ("TSLA", 445, 0.03))},
        "watchlist": ["NVDA", "AAPL", "MSFT", "TSLA"], "holdings": ["NVDA"],
        "news": [], "ticker_news": {}, "calendar": {"today": [], "week": []}, "earnings": [], "errors": [],
    }
    (OUT / f"{date}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
print("ok")
