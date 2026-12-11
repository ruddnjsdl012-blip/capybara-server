# FastAPI는 파이썬에서 API 서버를 빠르게 만들어 주는 프레임워크
import os.path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

# 서버 하나를 대표하는 앱 객체
app = FastAPI()


# GET / 요청에 서버 이름을 돌려준다
@app.get("/")
def root():
    return "카피바라 서버"


# GET /hello 요청에 인사를 JSON으로 돌려준다
@app.get("/hello")
def hello():
    return {"message": "안녕하세요"}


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


# GET /tables/attendance_reward 요청에 출석 보상표 CSV 파일을 돌려준다
@app.get("/tables/attendance_reward")
def attendance_reward():
    return FileResponse("tables/AttendanceRewardTable.csv")