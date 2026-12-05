"""AI가 작성한 content JSON 형식 검사."""
import json
import sys

REQUIRED = ["kst_date", "brief_type", "kakao_text", "ai_comment", "market_summary",
            "news", "indicator_today", "fx_comment", "stock_notes", "calendar_today",
            "calendar_month"]


def main(path: str) -> None:
    c = json.load(open(path, encoding="utf-8"))
    problems = [f"필수 항목 없음: {k}" for k in REQUIRED if k not in c]
    if len(c.get("kakao_text", "")) > 190:
        problems.append("kakao_text가 너무 깁니다 (190자 이내)")
    if not 1 <= len(c.get("news", [])) <= 6:
        problems.append("news는 1~6개")
    q = c.get("quote")
    if q is not None and not (q.get("url", "").startswith("http") and q.get("speaker") and q.get("date")):
        problems.append("quote에는 speaker, date, url(출처)이 꼭 있어야 합니다. 없으면 null")
    if c.get("brief_type") == "weekly" and not c.get("weekly"):
        problems.append("월요일(weekly)에는 weekly 항목이 필요합니다")
    if problems:
        print("\n".join(problems))
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main(sys.argv[1])
