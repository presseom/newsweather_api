# NewsWeather Hub API (초간단 연동용)

이 폴더는 **Streamlit 앱의 요약/원고 기능을 API로 노출**해, OpenAI **GPTs의 Actions**에서 호출할 수 있도록 만든 최소 예제입니다.

## 0) 준비물
- Python 3.10+
- Windows라면 "명령 프롬프트" 또는 "PowerShell"

## 1) 설치
```bash
pip install -r requirements.txt
```

## 2) 실행 (로컬)
```bash
# (선택) 운영 보안용 키. 로컬 테스트는 생략 가능
set API_SECRET=YOUR_SECRET_KEY

# 서버 실행
uvicorn api.server:app --host 0.0.0.0 --port 8000
```
- 브라우저에서 http://127.0.0.1:8000/docs 열기 → /summary, /bulletin 테스트 가능
- 헬스체크: http://127.0.0.1:8000/health

## 3) 테스트 JSON 예시
Swagger UI 또는 아래 curl 예시로 테스트하세요.

```bash
curl -X POST "http://127.0.0.1:8000/summary" ^
  -H "Content-Type: application/json" ^
  -d "{\"region\":\"전북 전주\",\"raw\":{\"Facts\":{\"dominant_sky\":\"흐림\",\"tmin\":25,\"tmax\":32,\"max_pop\":80,\"pty\":\"4\",\"wind_max\":5.0,\"hum_avg\":79},\"Meta\":{\"base\":\"20250905 1400\",\"grid\":\"nx:63, ny:89\",\"region\":\"전북 전주\"}}}"
```

```bash
curl -X POST "http://127.0.0.1:8000/bulletin" ^
  -H "Content-Type: application/json" ^
  -d "{\"region\":\"전북 전주\",\"raw\":{\"Facts\":{\"tmax\":32,\"max_pop\":80,\"pty\":\"4\"},\"Meta\":{\"region\":\"전북 전주\"}}}"
```

## 4) 배포(예시 흐름)
1. 이 폴더를 GitHub 저장소에 올림
2. Render.com (또는 Railway/Fly.io/Cloud Run 등)에서 **새 웹 서비스** 생성
3. Start command: `uvicorn api.server:app --host 0.0.0.0 --port $PORT`
4. 환경변수: `API_SECRET=실제_랜덤키`
5. 배포 후 `https://your-app.onrender.com` 같은 주소 확인
6. OpenAPI 문서: `https://your-app.onrender.com/openapi.json`

## 5) GPTs Actions 연결
- OpenAI → GPTs → (내 GPT) → Configure → **Actions** → **Add Action**
- "Import from URL"에 `https://your-app.onrender.com/openapi.json` 붙여넣기
- Authentication: **API Key**
  - Header name: `X-API-Key`
  - Default value: `API_SECRET` 값 입력
- 저장 후 테스트 프롬프트:
  - "전북 전주 예보 요약해줘" → /summary 호출
  - "특보 원고 만들어줘" → /bulletin 호출

## 6) 내 앱 로직 연결하기
- `core/writer.py`의 `summarize_forecast`, `write_bulletin`에
  기존 Streamlit `app.py`의 요약/원고 생성 로직을 그대로 옮기면
  GPTs에서도 동일한 결과를 얻게 됩니다.