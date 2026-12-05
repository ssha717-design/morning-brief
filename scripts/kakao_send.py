"""카카오톡 '나에게 보내기' (GitHub Actions에서 실행).

환경변수 (GitHub Secrets):
  KAKAO_REST_API_KEY   카카오 앱 REST API 키
  KAKAO_CLIENT_SECRET  (선택) 앱에서 Client Secret 을 켰다면
  KAKAO_REFRESH_TOKEN  최초 1회 발급받은 리프레시 토큰

사용:
  python3 scripts/kakao_send.py brief  content/2026-12-05.json  https://.../2026-12-05.pdf
  python3 scripts/kakao_send.py alert  "메시지 내용"
리프레시 토큰이 새로 발급되면 new_refresh_token.txt 에 저장합니다 (워크플로가 Secret 갱신).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

TOKEN_URL = "https://kauth.kakao.com/oauth/token"
SEND_URL = "https://kapi.kakao.com/v2/api/talk/memo/default/send"


def access_token() -> str:
    data = {
        "grant_type": "refresh_token",
        "client_id": os.environ["KAKAO_REST_API_KEY"],
        "refresh_token": os.environ["KAKAO_REFRESH_TOKEN"],
    }
    if os.environ.get("KAKAO_CLIENT_SECRET"):
        data["client_secret"] = os.environ["KAKAO_CLIENT_SECRET"]
    r = requests.post(TOKEN_URL, data=data, timeout=20)
    if r.status_code != 200:
        sys.exit(f"카카오 토큰 갱신 실패 ({r.status_code}): {r.text[:200]}\n"
                 "→ 리프레시 토큰이 만료됐을 수 있습니다. README의 '토큰 다시 발급' 참고.")
    j = r.json()
    if j.get("refresh_token"):  # 만료 1개월 전부터 새 토큰이 함께 옵니다
        Path("new_refresh_token.txt").write_text(j["refresh_token"])
        print("새 리프레시 토큰 발급됨 → Secret 갱신 필요")
    return j["access_token"]


def send(text: str, url: str | None = None, button: str = "브리핑 보기") -> None:
    tpl = {"object_type": "text", "text": text[:200],
           "link": {"web_url": url or "https://www.kakao.com", "mobile_web_url": url or "https://www.kakao.com"}}
    if url:
        tpl["button_title"] = button
    r = requests.post(SEND_URL, headers={"Authorization": f"Bearer {access_token()}"},
                      data={"template_object": json.dumps(tpl, ensure_ascii=False)}, timeout=20)
    if r.status_code != 200 or r.json().get("result_code") != 0:
        sys.exit(f"카카오 발송 실패 ({r.status_code}): {r.text[:200]}")
    print("카카오톡 발송 완료")


def main() -> None:
    mode = sys.argv[1]
    if mode == "brief":
        c = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        title = "📈 미 증시 주간 프리뷰" if c.get("brief_type") == "weekly" else "📈 미 증시 모닝 브리핑"
        text = f"{title} {c['kst_date'][5:].replace('-', '/')}\n\n{c['kakao_text']}"
        send(text, sys.argv[3])
    elif mode == "alert":
        send("⚠️ 모닝 브리핑 알림\n\n" + sys.argv[2])
    else:
        sys.exit("mode: brief | alert")


if __name__ == "__main__":
    main()
