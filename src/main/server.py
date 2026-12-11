# FastAPI는 파이썬에서 API 서버를 빠르게 만들어 주는 프레임워크
import csv
import os.path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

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


# 출석 보상표 CSV를 읽어 하루에 하나씩 딕셔너리로 만든다
def read_rewards() -> list[dict]:
    rewards = []
    with open("tables/AttendanceRewardTable.csv", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            rewards.append({"day": int(row["day"]), "type": row["type"], "amount": int(row["amount"])})
    return rewards


# GET /tables/attendance_reward 요청에 출석 보상표 CSV를 JSON으로 바꿔 돌려준다
@app.get("/tables/attendance_reward")
def attendance_reward():
    return read_rewards()


# GET /add?number1=1&number2=2 요청에 두 수를 더해 돌려준다
@app.get("/add")
def add(number1: int, number2: int):
    return {"result": number1 + number2}


# GET /sub?number1=5&number2=2 요청에 앞의 수에서 뒤의 수를 빼 돌려준다
@app.get("/sub")
def sub(number1: int, number2: int):
    return {"result": number1 - number2}


# GET /mul?number1=3&number2=4 요청에 두 수를 곱해 돌려준다
@app.get("/mul")
def mul(number1: int, number2: int):
    return {"result": number1 * number2}


# GET /div?number1=7&number2=2 요청에 앞의 수를 뒤의 수로 나눠 돌려준다
@app.get("/div")
def div(number1: int, number2: int):
    # 0으로는 나눌 수 없으므로 400으로 답한다
    if number2 == 0:
        raise HTTPException(status_code=400, detail="0으로 나눌 수 없습니다.")
    return {"result": number1 / number2}
