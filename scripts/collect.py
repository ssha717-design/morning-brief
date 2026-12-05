"""숫자·뉴스·일정 수집 스크립트 (GitHub Actions에서 실행).

결과: data/YYYY-MM-DD.json (한국 날짜 기준)
AI는 이 파일만 읽고 글을 씁니다. 숫자는 전부 여기서 나옵니다.
"""
from __future__ import annotations

import csv
import html
import io
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import feedparser
import requests
import yaml
import yfinance as yf

ROOT = Path(__file__).resolve().parent.parent
KST = ZoneInfo("Asia/Seoul")
ET = ZoneInfo("America/New_York")
UA = {"User-Agent": "Mozilla/5.0 (morning-brief bot)"}
errors: list[str] = []


def log_err(msg: str) -> None:
    print("[warn]", msg, file=sys.stderr)
    errors.append(msg)


# ───────────────────────── 시세 ─────────────────────────
def series_stats(close) -> dict | None:
    close = close.dropna()
    if len(close) < 2:
        return None
    last, prev = float(close.iloc[-1]), float(close.iloc[-2])
    week_base = float(close.iloc[-6]) if len(close) >= 6 else float(close.iloc[0])
    month_base = float(close.iloc[-22]) if len(close) >= 22 else float(close.iloc[0])
    pct = lambda a, b: round((a / b - 1) * 100, 2) if b else None
    return {
        "last": round(last, 4),
        "prev": round(prev, 4),
        "change": round(last - prev, 4),
        "change_pct": pct(last, prev),
        "week_change_pct": pct(last, week_base),
        "month_change_pct": pct(last, month_base),
        "as_of": str(close.index[-1].date()),
        "spark": [round(float(v), 4) for v in close.tolist()[-22:]],
        # 이동평균선 (5·20·60 거래일 종가 평균)
        **{f"ma{n}": round(float(close.iloc[-n:].mean()), 4) for n in (5, 20, 60) if len(close) >= n},
        # 기간별 등락 (달력 기준: 해당 날짜 이전 마지막 거래일 종가 대비)
        **period_returns(close),
    }


def period_returns(close) -> dict:
    import pandas as pd
    out = {}
    last_dt, last = close.index[-1], float(close.iloc[-1])
    for key, months in (("m3_change_pct", 3), ("y1_change_pct", 12), ("y3_change_pct", 36), ("y5_change_pct", 60)):
        target = last_dt - pd.DateOffset(months=months)
        base = close[close.index <= target]
        if len(base):  # 상장 기간이 짧으면 생략
            out[key] = round((last / float(base.iloc[-1]) - 1) * 100, 2)
    return out


def fetch_quotes(symbols: list[str], period: str = "6mo") -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not symbols:
        return out
    try:
        df = yf.download(symbols, period=period, interval="1d", auto_adjust=False,
                         progress=False, group_by="ticker", threads=False)
    except Exception as e:  # noqa: BLE001
        log_err(f"yfinance 다운로드 실패: {e}")
        return out
    missing = []
    for s in symbols:
        try:
            close = df[s]["Close"] if len(symbols) > 1 else df["Close"]
            if hasattr(close, "columns"):  # 단일 티커에서 MultiIndex 인 경우
                close = close.iloc[:, 0]
            st = series_stats(close)
            if st:
                out[s] = st
            else:
                missing.append(s)
        except Exception:  # noqa: BLE001
            missing.append(s)
    # 빠진 종목은 하나씩 다시 시도
    for s in missing:
        time.sleep(1)
        try:
            h = yf.Ticker(s).history(period=period, interval="1d", auto_adjust=False)
            st = series_stats(h["Close"]) if len(h) else None
            if st:
                out[s] = st
                continue
        except Exception as e:  # noqa: BLE001
            log_err(f"{s}: {e}")
            continue
        log_err(f"{s}: 데이터 부족")
    return out


def fetch_treasury() -> dict[str, dict]:
    """미 재무부 공식 수익률 곡선 (2년·10년)."""
    year = datetime.now(ET).year
    rows: list[dict] = []
    for y in (year - 1, year):
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
               f"daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve"
               f"&field_tdr_date_value={y}&page&_format=csv")
        try:
            r = requests.get(url, headers=UA, timeout=30)
            r.raise_for_status()
            rows += list(csv.DictReader(io.StringIO(r.text)))
        except Exception as e:  # noqa: BLE001
            log_err(f"재무부 금리 {y}: {e}")
    rows = [r for r in rows if r.get("Date")]
    rows.sort(key=lambda r: datetime.strptime(r["Date"], "%m/%d/%Y"))
    out = {}
    for key, col in (("US2Y", "2 Yr"), ("US10Y", "10 Yr")):
        vals = [(r["Date"], float(r[col])) for r in rows if r.get(col)]
        if len(vals) < 2:
            continue
        last_d, last = vals[-1]
        prev = vals[-2][1]
        week = vals[-6][1] if len(vals) >= 6 else vals[0][1]
        month = vals[-22][1] if len(vals) >= 22 else vals[0][1]
        out[key] = {
            "last": last, "prev": prev,
            "change": round(last - prev, 3),
            "change_bp": round((last - prev) * 100, 1),
            "week_change_bp": round((last - week) * 100, 1),
            "month_change_bp": round((last - month) * 100, 1),
            "as_of": datetime.strptime(last_d, "%m/%d/%Y").date().isoformat(),
            "spark": [v for _, v in vals[-22:]],
            "source": "U.S. Treasury",
        }
    return out


# ───────────────────────── 뉴스 ─────────────────────────
def clean(text: str, limit: int = 300) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def parse_feed(url: str, name: str, limit: int, since: datetime) -> list[dict]:
    try:
        r = requests.get(url, headers=UA, timeout=20)
        r.raise_for_status()
        feed = feedparser.parse(r.content)
    except Exception as e:  # noqa: BLE001
        log_err(f"RSS {name}: {e}")
        return []
    items = []
    for e in feed.entries:
        t = e.get("published_parsed") or e.get("updated_parsed")
        pub = datetime(*t[:6], tzinfo=timezone.utc) if t else None
        if pub and pub < since:
            continue
        items.append({
            "title": clean(e.get("title", ""), 200),
            "summary": clean(e.get("summary", "")),
            "url": e.get("link", ""),
            "source": name,
            "published_kst": pub.astimezone(KST).strftime("%m/%d %H:%M") if pub else "",
        })
        if len(items) >= limit:
            break
    return items


def fetch_ticker_news(t: str, limit: int, since: datetime) -> list[dict]:
    """종목별 뉴스 (Yahoo Finance)."""
    try:
        raw = yf.Ticker(t).news or []
    except Exception as e:  # noqa: BLE001
        log_err(f"{t} 뉴스: {e}")
        return []
    items = []
    for n in raw:
        c = n.get("content", n)
        title = c.get("title", "")
        url = (c.get("canonicalUrl") or {}).get("url") or c.get("link", "")
        prov = (c.get("provider") or {}).get("displayName") or c.get("publisher", "Yahoo Finance")
        pub = None
        if c.get("pubDate"):
            try:
                pub = datetime.fromisoformat(c["pubDate"].replace("Z", "+00:00"))
            except ValueError:
                pub = None
        elif c.get("providerPublishTime"):
            pub = datetime.fromtimestamp(c["providerPublishTime"], tz=timezone.utc)
        if pub and pub < since:
            continue
        if title:
            items.append({"title": clean(title, 200), "summary": clean(c.get("summary", "")),
                          "url": url, "source": prov,
                          "published_kst": pub.astimezone(KST).strftime("%m/%d %H:%M") if pub else ""})
        if len(items) >= limit:
            break
    return items


# ───────────────────────── 일정 ─────────────────────────
def fetch_calendar(now_kst: datetime) -> dict:
    url = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
    try:
        r = requests.get(url, headers=UA, timeout=20)
        r.raise_for_status()
        events = r.json()
    except Exception as e:  # noqa: BLE001
        log_err(f"경제 일정: {e}")
        return {"today": [], "week": []}
    start = now_kst.replace(hour=8, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    week, today = [], []
    for ev in events:
        if ev.get("country") != "USD" or ev.get("impact") not in ("High", "Medium"):
            continue
        try:
            dt = datetime.fromisoformat(ev["date"]).astimezone(KST)
        except Exception:  # noqa: BLE001
            continue
        item = {
            "title": ev.get("title", ""),
            "kst": dt.strftime("%m/%d(%a) %H:%M"),
            "kst_iso": dt.isoformat(),
            "impact": ev.get("impact"),
            "forecast": ev.get("forecast", ""),
            "previous": ev.get("previous", ""),
        }
        week.append(item)
        if start <= dt < end:
            today.append(item)
    return {"today": today, "week": week}


def fetch_earnings(tickers: list[str]) -> list[dict]:
    out = []
    for t in tickers:
        try:
            cal = yf.Ticker(t).calendar or {}
            dates = cal.get("Earnings Date") or []
            if dates:
                out.append({"ticker": t, "date": str(dates[0])})
        except Exception as e:  # noqa: BLE001
            log_err(f"{t} 실적일: {e}")
    return sorted(out, key=lambda x: x["date"])


# ───────────────────────── 메인 ─────────────────────────
def main() -> None:
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    now = datetime.now(KST)
    date = now.date().isoformat()
    brief_type = "weekly" if now.weekday() == 0 else "daily"
    tickers = list(dict.fromkeys((cfg.get("watchlist") or []) + (cfg.get("holdings") or [])))

    ind_syms = {k: v["symbol"] for k, v in cfg["indicators"].items() if v.get("symbol")}
    fx_syms = {k: v["symbol"] for k, v in cfg["fx"].items()}
    all_syms = list(cfg["indices"]) + list(ind_syms.values()) + list(fx_syms.values())
    quotes = fetch_quotes(all_syms)
    quotes.update(fetch_quotes(tickers, period="10y"))  # 종목은 넉넉히 받아 5년 전 종가까지 확보 (3개월·1년·3년·5년 등락용)

    indicators = {}
    treasury = fetch_treasury()
    latest = max((quotes[s]["as_of"] for s in cfg["indices"] if s in quotes), default="")  # 지수 기준일
    for key, meta in cfg["indicators"].items():
        d = treasury.get(key)
        yq = quotes.get(meta.get("symbol", ""))
        if yq and (not d or d["as_of"] < yq["as_of"]):  # 재무부 자료가 하루 늦으면 Yahoo 값 사용
            d = yq
        if d and d["as_of"] < latest:
            d = {**d, "stale": True}
        if d:
            indicators[key] = {**d, "name": meta["name"], "unit": meta["unit"], "explain": meta["explain"]}
        else:
            log_err(f"지표 {key} 없음")

    fx = {}
    for key, meta in cfg["fx"].items():
        d = quotes.get(meta["symbol"])
        if not d:
            log_err(f"환율 {key} 없음")
            continue
        m = meta.get("multiplier", 1)
        if m != 1:
            d = {**d, **{k: round(d[k] * m, 2) for k in ("last", "prev", "change")},
                 "spark": [round(v * m, 2) for v in d["spark"]]}
        fx[key] = {**d, "name": meta["name"], "unit": meta["unit"]}

    since = datetime.now(timezone.utc) - timedelta(hours=72 if brief_type == "weekly" else 30)
    news = []
    for f in cfg["news_feeds"]:
        news += parse_feed(f["url"], f["name"], cfg.get("news_per_feed", 8), since)
    ticker_news = {}
    for t in tickers:
        time.sleep(1)
        ticker_news[t] = fetch_ticker_news(t, cfg.get("news_per_ticker", 3), since)

    data = {
        "kst_date": date,
        "brief_type": brief_type,
        "generated_at_kst": now.strftime("%Y-%m-%d %H:%M"),
        "indices": {s: {**quotes[s], "name": n} for s, n in cfg["indices"].items() if s in quotes},
        "indicators": indicators,
        "fx": fx,
        "stocks": {t: quotes[t] for t in tickers if t in quotes},
        "watchlist": cfg.get("watchlist") or [],
        "holdings": cfg.get("holdings") or [],
        "news": news,
        "ticker_news": ticker_news,
        "calendar": fetch_calendar(now),
        "earnings": fetch_earnings(tickers),
        "errors": errors,
    }
    (ROOT / "data").mkdir(exist_ok=True)
    out = ROOT / "data" / f"{date}.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"saved {out} (errors: {len(errors)})")
    if not data["indices"]:
        sys.exit("지수 데이터를 하나도 받지 못했습니다.")


if __name__ == "__main__":
    main()
