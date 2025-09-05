import os
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .models import ForecastInput, SummaryResponse, BulletinResponse
from core.writer import summarize_forecast, write_bulletin

API_SECRET = os.getenv("API_SECRET")

app = FastAPI(
    title="NewsWeather Hub API",
    version="1.0.0",
    description="예보 요약·특보 원고 생성 API"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 운영 시 특정 도메인으로 제한 권장
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def _auth(x_api_key: str | None):
    if not API_SECRET:
        # 개발/테스트 편의를 위해 secret 미설정 시 우회 (운영에서는 반드시 설정)
        return
    if x_api_key != API_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")

@app.post("/summary", response_model=SummaryResponse)
def summary(payload: ForecastInput, x_api_key: str | None = Header(None)):
    _auth(x_api_key)
    result = summarize_forecast(payload.raw)
    return SummaryResponse(**result)

@app.post("/bulletin", response_model=BulletinResponse)
def bulletin(payload: ForecastInput, x_api_key: str | None = Header(None)):
    _auth(x_api_key)
    result = write_bulletin(payload.raw)
    return BulletinResponse(**result)

@app.get("/health")
def health():
    return {"ok": True}