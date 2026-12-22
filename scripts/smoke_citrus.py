"""켜져 있는 귤 농장 서버에 가입, 저장, 불러오기, 출석, 룰렛, 토큰 갱신을 차례로 해 보는 점검 스크립트.

시험 계정이 하나 만들어진다. 실제 Supabase에 가입할 때는 받아 볼 수 있는 이메일을 --email로 꼭 알려 준다.
실행: uv run python scripts/smoke_citrus.py [--url http://127.0.0.1:8100] [--email 새이메일] [--password 비밀번호]
"""

import argparse
import sys
import time
import uuid

import httpx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8100")
    parser.add_argument("--email")
    parser.add_argument("--password", default="citrus-test-1234")
    args = parser.parse_args()
    http = httpx.Client(base_url=args.url, timeout=20)

    def step(name, response, expected=200):
        good = response.status_code == expected
        print(f"[{'성공' if good else '실패'}] {name}: {response.status_code}" + ("" if good else f" {response.text}"))
        if not good:
            sys.exit(1)
        return response.json()

    health = step("서버와 기획 값 테이블", http.get("/citrus/health"))
    print(f"       저장소: {health['store']}")
    if args.email is None:
        # 남의 주소로 가입 메일이 가지 않도록, 가짜 주소는 로컬 저장소에서만 쓴다
        if health["store"] != "local":
            sys.exit("실제 서버에서는 --email로 받아 볼 수 있는 이메일을 알려 주세요.")
        args.email = f"citrus.test.{int(time.time())}@example.com"
    step("기획 값", http.get("/citrus/specs"))
    step("공지", http.get("/citrus/notices"))
    account = {"email": args.email, "password": args.password}
    session = step("가입", http.post("/citrus/auth/register", json=account))
    step("로그인", http.post("/citrus/auth/login", json=account))
    headers = {"Authorization": f"Bearer {session['access_token']}"}

    player = step("진행 데이터 불러오기", http.get("/citrus/player", headers=headers))
    revision = player["revision"]
    body = {"revision": revision, "save": {"tangerines": 123, "lifetime_earned": 123}}
    step("저장", http.put("/citrus/player", headers=headers, json=body))
    step("옛 데이터로 덮어쓰기 막기", http.put("/citrus/player", headers=headers, json=body), 409)
    loaded = step("다시 불러오기", http.get("/citrus/player", headers=headers))
    assert loaded["save"]["tangerines"] == 123, "저장한 값과 다릅니다"

    reward = step("출석", http.post("/citrus/daily/attendance", headers=headers, json={"request_id": str(uuid.uuid4())}))
    print(f"       보상: {reward['reward']['label']}")
    reward = step("룰렛", http.post("/citrus/daily/roulette", headers=headers, json={"request_id": str(uuid.uuid4())}))
    print(f"       보상: {reward['reward']['label']}")
    step("토큰 갱신", http.post("/citrus/auth/refresh", json={"refresh_token": session["refresh_token"]}))
    print("모두 성공했습니다.")


if __name__ == "__main__":
    main()
