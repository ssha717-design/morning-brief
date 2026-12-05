"""최초 1회: 인가 코드 → 리프레시 토큰 발급 (GitHub Actions에서 실행, 토큰은 화면에 출력하지 않음)."""
import os
import sys
from pathlib import Path

import requests

code = sys.argv[1].strip()
if "code=" in code:  # 주소 전체를 붙여넣은 경우
    code = code.split("code=", 1)[1].split("&", 1)[0]
data = {
    "grant_type": "authorization_code",
    "client_id": os.environ["KAKAO_REST_API_KEY"],
    "redirect_uri": "https://localhost",
    "code": code,
}
if os.environ.get("KAKAO_CLIENT_SECRET"):
    data["client_secret"] = os.environ["KAKAO_CLIENT_SECRET"]
r = requests.post("https://kauth.kakao.com/oauth/token", data=data, timeout=20)
if r.status_code != 200 or "refresh_token" not in r.json():
    err = r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text[:200]
    sys.exit(f"토큰 발급 실패: {err}\n→ 인가 코드는 한 번만, 몇 분 안에 써야 합니다. 주소를 다시 열어 새 코드를 받아주세요.")
Path("new_refresh_token.txt").write_text(r.json()["refresh_token"])
print("리프레시 토큰 발급 성공")
