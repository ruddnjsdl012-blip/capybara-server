# FastAPI는 파이썬에서 API 서버를 빠르게 만들어 주는 프레임워크
import os.path
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer
from pydantic import BaseModel
from supabase_auth.errors import AuthApiError, AuthInvalidJwtError

from src.core.supabase import make_supabase_client

# 서버 하나를 대표하는 앱 객체
app = FastAPI()


# GET / 요청에 서버 이름을 돌려준다
@app.get("/")
def root():
    return "카피바라 서버"


# GET /hello?name=몽일 요청에 이름을 넣어 인사한다
@app.get("/hello")
def hello(name: str = "카피바라"):
    return {"message": f"안녕하세요, {name}님"}


# GET /image/capybara 요청에 카피바라 그림 파일을 돌려준다
@app.get("/image/capybara")
def capybara():
    return FileResponse("images/capybara.png")


# 경로 매개변수: 경로를 변수로 받는다
# GET /image/{name} 요청에 name과 같은 이름의 그림을 돌려준다
@app.get("/image/{name}")
def image(name: str):
    """name에 따라 이미지를 제공합니다"""
    if os.path.exists(f"images/{name}.png"):
        return FileResponse(f"images/{name}.png")
    else:
        raise HTTPException(status_code=404, detail="그런 이미지는 없습니다.")


# GET /tables/attendance_reward 요청에 attendance_rewards 테이블의 보상표를 1일차부터 돌려준다
@app.get("/tables/attendance_reward")
def attendance_reward():
    client = make_supabase_client()
    result = (
        client.table("attendance_rewards")
        .select("day,type,amount")
        .order("day")
        .execute()
    )
    return {"rewards": result.data}


# GET /tables/upgrade_spec 요청에 upgrade_specs 테이블의 업그레이드 기획 값을 돌려준다
@app.get("/tables/upgrade_spec")
def upgrade_spec():
    client = make_supabase_client()
    result = (
        client.table("upgrade_specs")
        .select(
            "type,display_name,description_format,cost_currency_type,"
            "base_cost,cost_growth_rate,effect_per_level,max_level"
        )
        .order("type")
        .execute()
    )
    return {"specs": result.data}


# GET /calculate/add?number1=1&number2=2 요청에 두 수를 더해 돌려준다
@app.get("/calculate/add")
def add(number1: int, number2: int):
    return {"result": number1 + number2}


# GET /calculate/sub?number1=5&number2=2 요청에 앞의 수에서 뒤의 수를 빼 돌려준다
@app.get("/calculate/sub")
def sub(number1: int, number2: int):
    return {"result": number1 - number2}


# GET /calculate/mul?number1=3&number2=4 요청에 두 수를 곱해 돌려준다
@app.get("/calculate/mul")
def mul(number1: int, number2: int):
    return {"result": number1 * number2}


# GET /calculate/div?number1=7&number2=2 요청에 앞의 수를 뒤의 수로 나눠 돌려준다
@app.get("/calculate/div")
def div(number1: int, number2: int):
    # 0으로는 나눌 수 없으므로 400으로 답한다
    if number2 == 0:
        raise HTTPException(status_code=400, detail="0으로 나눌 수 없습니다.")
    return {"result": number1 / number2}


# 가입과 로그인 요청이 같이 쓰는 본문의 모양
class AccountRequest(BaseModel):
    email: str
    password: str


# POST /auth/register 요청이 오면 Supabase Auth에 가입시킨다
@app.post("/auth/register")
def register(body: AccountRequest):
    client = make_supabase_client()

    try:
        client.auth.sign_up({"email": body.email, "password": body.password})
    except AuthApiError as error:
        # 이미 있는 이메일이면 전처럼 400과 이유를 돌려준다
        if error.code == "user_already_exists":
            raise HTTPException(status_code=400, detail="이미 가입한 이메일입니다.")
        raise

    return {"result": True}


# POST /auth/login 요청이 오면 Supabase Auth에 로그인하고 이메일과 토큰을 돌려준다
@app.post("/auth/login")
def login(body: AccountRequest):
    client = make_supabase_client()

    try:
        result = client.auth.sign_in_with_password({"email": body.email, "password": body.password})
    except AuthApiError as error:
        # 없는 이메일이든 틀린 비밀번호든 같은 401로 돌려준다
        if error.code == "invalid_credentials":
            raise HTTPException(status_code=401, detail="이메일 또는 비밀번호가 올바르지 않습니다.")
        raise

    return {"email": result.user.email, "access_token": result.session.access_token}


# 요청 헤더에서 「Authorization: Bearer 토큰」을 읽는다.
bearer_scheme = HTTPBearer(auto_error=False)


# 토큰을 Supabase Auth에 보내 누가 보낸 요청인지 알아낸다
def get_current_user(credentials=Depends(bearer_scheme)):
    # 토큰을 안 보냈으면 401로 돌려준다
    if credentials is None:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")

    client = make_supabase_client()

    try:
        result = client.auth.get_user(credentials.credentials)
    except (AuthApiError, AuthInvalidJwtError):
        # 틀렸거나 만료된 토큰이다
        raise HTTPException(status_code=401, detail="로그인이 필요합니다.")

    return {"user_id": result.user.id, "email": result.user.email}


# GET /player 요청에 player_data 테이블에서 로그인한 계정의 행을 찾아 진행 데이터를 돌려준다
@app.get("/player")
def get_player(user=Depends(get_current_user)):
    client = make_supabase_client()

    result = (
        client.table("player_data")
        .select("data")
        .eq("user_id", user["user_id"])
        .execute()
    )

    # 아직 저장한 적이 없으면 빈 객체를 돌려준다
    if not result.data:
        return {}

    return result.data[0]["data"]


# POST /player 요청이 오면 로그인한 계정의 행을 수정하거나, 없으면 새로 추가한다
@app.post("/player")
def save_player(player_data: dict, user=Depends(get_current_user)):
    client = make_supabase_client()

    client.table("player_data").upsert(
        {
            "user_id": user["user_id"],
            "data": player_data,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        },
        on_conflict="user_id",
    ).execute()

    return player_data
