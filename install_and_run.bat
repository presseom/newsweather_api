@echo off
REM 간편 실행 스크립트: 필요한 패키지 설치 후 앱 실행
setlocal
cd /d %~dp0

echo.
echo [1/2] 패키지 설치 중... (최초 1회만 오래 걸립니다)
py -m pip install --upgrade pip
py -m pip install streamlit requests pytz google-generativeai openai

echo.
echo [2/2] 앱 실행!
py -m streamlit run KMA_Anchor_Streamlit_App.py
endlocal
