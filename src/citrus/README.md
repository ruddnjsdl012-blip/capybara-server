# 카피바라 귤 왕국 서버

Unity 게임 「카피바라 귤 왕국」의 게임 서버입니다. 기존 `src/main.py`와 따로 켜지는 앱입니다.

## 켜기

| 목적 | 명령 | 저장 위치 |
| --- | --- | --- |
| 개발 | `powershell -ExecutionPolicy Bypass -File scripts/run_citrus_local.ps1` | `.local/citrus_store.json` |
| 실제 | `powershell -ExecutionPolicy Bypass -File scripts/run_citrus.ps1` | Supabase |

실제 서버로 켜기 전에 `sql/citrus_farm.sql`을 Supabase의 SQL Editor에서 한 번 실행합니다.
켠 뒤 `uv run python scripts/smoke_citrus.py`로 전체 흐름을 점검합니다. 시험 계정이 하나 만들어집니다.

## 배포한 서버

itch.io의 게임은 이 서버를 TypeScript로 옮긴 Supabase Edge Function을 부릅니다. 코드는 `supabase/functions/citrus/index.ts`입니다.
주소, 규칙, 응답이 같으므로 한쪽을 고치면 다른 쪽도 함께 고칩니다.

- 함수 이름은 `citrus`로 하고 Verify JWT를 끕니다. 로그인이 필요한 요청은 코드가 직접 확인합니다.
- 키는 Supabase가 넣어 주므로 따로 적지 않습니다. 관리자 키는 쓰지 않습니다.
- 점검: `uv run python scripts/smoke_citrus.py --url https://프로젝트.supabase.co/functions/v1 --email 받아볼수있는이메일`

## API

| 요청 | 하는 일 | 로그인 |
| --- | --- | --- |
| `GET /citrus/health` | 서버와 데이터베이스 상태 | |
| `POST /citrus/auth/register`, `/login`, `/refresh` | 가입, 로그인, 토큰 갱신 | |
| `GET /citrus/specs` | 건물, 연구, 업적, 보상표, 밸런스 | |
| `GET /citrus/notices` | 공지 | |
| `GET /citrus/player`, `PUT /citrus/player` | 진행 데이터 불러오기와 저장 | 필요 |
| `GET /citrus/daily` | 출석과 룰렛 상태 | 필요 |
| `POST /citrus/daily/attendance`, `/roulette` | 보상 받기 | 필요 |

오류는 모두 `{"code": "...", "message": "..."}` 모양입니다.

## 설계에서 정한 것

- **저장 충돌**: 저장할 때마다 `revision`이 1씩 늘어납니다. 게임이 본 번호와 다르면 409로 거절해, 두 곳에서 켠 게임이 서로를 덮지 않습니다.
- **보상 재시도**: 게임이 요청마다 `request_id`를 만듭니다. 응답이 사라져 같은 번호로 다시 보내면 처음과 같은 보상을 돌려주고, 두 번 주지 않습니다.
- **시간**: 자리를 비운 시간과 출석 날짜는 서버 시계로 잽니다. 기기 시계를 바꿔도 소용없습니다.
- **룰렛**: 결과는 서버가 뽑고 게임은 연출만 합니다.
- **RLS**: 플레이어의 토큰으로 데이터베이스에 접속하므로, 서버 코드에 실수가 있어도 다른 계정의 행은 열리지 않습니다.
- **저장소 교체**: `CitrusStore` 약속을 Supabase와 로컬 파일이 함께 지켜, 데이터베이스 없이 개발하고 테스트합니다.

## 알고 있는 한계

- 귤의 양은 게임이 계산해 보냅니다. 서버는 음수, 무한대, 누적값 감소만 막으므로 숫자를 조작한 저장을 모두 걸러 내지는 못합니다.
- 기획 값은 60초 동안 캐시합니다. Supabase에서 숫자를 바꾸면 최대 1분 뒤에 반영됩니다.
