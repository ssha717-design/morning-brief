# 📈 미 증시 모닝 브리핑 (카카오톡 자동 발송)

매일 아침 미 증시·주가·환율·지표·경제일정 브리핑 PDF를 카카오톡으로 받습니다.
**추가 결제 없음:** GitHub Actions(무료) + Claude 구독 예약 작업.

## 하루 흐름 (한국시간)
| 시각 | 하는 일 | 담당 |
|---|---|---|
| 06:40 | 시세·금리·환율·뉴스 RSS·경제일정 수집 → `data/날짜.json` | GitHub Actions `collect-data` |
| 07:10 | 데이터 읽기 + 웹 검색(최대 5회)으로 맥락·인용 보충 → `content/날짜.json` | Claude 예약 작업 (`CLAUDE_TASK.md`) |
| 07:15~ | PDF 생성 → 웹 게시 → 카카오톡 발송 | GitHub Actions `publish-brief` |
| 08:20 | 오늘 자료가 안 나갔으면 실패 알림 | GitHub Actions `watchdog` |

- 화~토: 데일리 브리핑 / 월: 주간 프리뷰 / 일: 쉼
- 종목·지표 변경: `config.yaml`만 수정

## 처음 설정 (한 번만)

### 1. GitHub
1. 이 폴더를 **공개(Public)** 저장소로 올립니다 (무료 GitHub Pages 사용을 위해).
2. 저장소 **Settings → Pages → Source: GitHub Actions** 선택.
3. **Settings → Actions → General → Workflow permissions: Read and write** 선택.

### 2. 카카오 (Kakao Developers)
1. https://developers.kakao.com → 내 애플리케이션 → **애플리케이션 추가**
2. **앱 키 → REST API 키** 복사
3. **카카오 로그인 → 활성화 ON**, Redirect URI에 `https://localhost` 추가
4. **동의항목 → 카카오톡 메시지 전송(talk_message)** 선택 동의로 설정
5. **플랫폼 → Web → 사이트 도메인**에 `https://<GitHub아이디>.github.io` 추가 (PDF 링크용)
6. 브라우저에서 아래 주소 열기 → 로그인·동의 → 이동된 주소의 `code=` 뒤 값을 복사
   ```
   https://kauth.kakao.com/oauth/authorize?client_id=<REST_API_키>&redirect_uri=https://localhost&response_type=code&scope=talk_message
   ```
7. 리프레시 토큰 받기 (터미널 또는 Claude에게 부탁):
   ```
   curl -X POST https://kauth.kakao.com/oauth/token \
     -d grant_type=authorization_code -d client_id=<REST_API_키> \
     -d redirect_uri=https://localhost -d code=<복사한_code>
   ```
   응답의 `refresh_token` 값을 보관합니다.

### 3. GitHub Secrets (Settings → Secrets and variables → Actions)
| 이름 | 값 |
|---|---|
| `KAKAO_REST_API_KEY` | REST API 키 |
| `KAKAO_REFRESH_TOKEN` | 위에서 받은 refresh_token |
| `KAKAO_CLIENT_SECRET` | (Client Secret을 켠 경우만) |
| `GH_PAT` | (선택) 토큰 자동 갱신용. 이 저장소에 *Secrets: Read and write* 권한을 준 Fine-grained 토큰 |

`GH_PAT`이 없으면 약 2개월마다 "토큰 만료 예정" 카톡이 오고, 그때 2-6~7단계를 다시 해서 `KAKAO_REFRESH_TOKEN`만 바꾸면 됩니다.

### 4. 테스트
Actions 탭 → `collect-data` → **Run workflow** → 성공하면 Claude 예약 작업 실행 → 카톡 확인.

## 파일 구성
```
config.yaml                 종목·지표·뉴스 출처 설정
CLAUDE_TASK.md              Claude 예약 작업 지침 (글쓰기 규칙·스키마)
scripts/collect.py          숫자·뉴스·일정 수집
scripts/render.py           PDF 생성 (모바일 세로형)
scripts/kakao_send.py       카카오톡 나에게 보내기
scripts/validate_content.py AI 작성 결과 형식 검사
.github/workflows/          자동 실행 일정
samples/                    디자인 확인용 예시 데이터
```
