# -*- coding: utf-8 -*-
"""
KMA 동네예보 + LLM 앵커멘트 자동 생성 (쉬운버전)
- secrets.toml 없어도 동작: 사이드바에서 키 직접 입력
- 네트워크 이슈 대비: HTTP 재시도 / 프록시 무시 / SSL 검증 건너뛰기 옵션
"""
from __future__ import annotations
import os, math, json, requests, datetime as dt
from typing import Dict, List, Tuple
import streamlit as st
import pytz

st.set_page_config(page_title="동네예보 앵커멘트(쉬운버전)", layout="wide")
KST = pytz.timezone("Asia/Seoul")

# ---------- 좌표 변환 (WGS84 -> KMA DFS) ----------
RE = 6371.00877; GRID = 5.0; SLAT1 = 30.0; SLAT2 = 60.0; OLON = 126.0; OLAT = 38.0; XO = 43.0; YO = 136.0
DEGRAD = math.pi / 180.0
re = RE/GRID
slat1 = SLAT1*DEGRAD; slat2 = SLAT2*DEGRAD; olon = OLON*DEGRAD; olat = OLAT*DEGRAD
sn = math.tan(math.pi*0.25 + slat2*0.5)/math.tan(math.pi*0.25 + slat1*0.5)
sn = math.log(math.cos(slat1)/math.cos(slat2))/math.log(sn)
sf = math.tan(math.pi*0.25 + slat1*0.5); sf = math.pow(sf, sn)*math.cos(slat1)/sn
ro = math.tan(math.pi*0.25 + olat*0.5); ro = re*sf/math.pow(ro, sn)
def latlon_to_grid(lat: float, lon: float) -> Tuple[int,int]:
    ra = math.tan(math.pi*0.25 + lat*DEGRAD*0.5); ra = re*sf/math.pow(ra, sn)
    theta = lon*DEGRAD - olon
    if theta > math.pi: theta -= 2.0*math.pi
    if theta < -math.pi: theta += 2.0*math.pi
    theta *= sn
    x = ra*math.sin(theta) + XO; y = ro - ra*math.cos(theta) + YO
    return int(round(x)), int(round(y))

# ---------- KMA 호출 ----------
KMA_HTTPS = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst"
KMA_HTTP  = "http://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst"
KMA_BASE_HOURS = [2,5,8,11,14,17,20,23]

@st.cache_data(show_spinner=False, ttl=60*10)
def fetch_kma_forecast(lat: float, lon: float, target_date: dt.date, service_key: str,
                       verify_ssl: bool=True, force_http: bool=True, ignore_proxies: bool=True, debug: bool=False) -> Dict:
    now = dt.datetime.now(KST)
    cand = None
    for h in KMA_BASE_HOURS:
        t = dt.datetime.combine(target_date, dt.time(h,0,tzinfo=KST))
        if now >= t + dt.timedelta(minutes=40):
            cand = t
    if cand is None:
        cand = dt.datetime.combine(target_date - dt.timedelta(days=1), dt.time(23,0,tzinfo=KST))

    base_date = cand.strftime("%Y%m%d"); base_time = cand.strftime("%H%M")
    nx, ny = latlon_to_grid(lat, lon)
    params = dict(serviceKey=service_key, pageNo=1, numOfRows=1000, dataType="JSON",
                  base_date=base_date, base_time=base_time, nx=nx, ny=ny)
    headers = {"User-Agent":"Mozilla/5.0 (KMA-Anchor-Easy)"}
    proxies = {} if ignore_proxies else None

    # try HTTPS first
    def _try(url, verify):
        resp = requests.get(url, params=params, timeout=25, verify=verify, proxies=proxies, headers=headers)
        resp.raise_for_status()
        ctype = resp.headers.get("Content-Type","")
        text = resp.text or ""
        if "json" not in ctype.lower() or not text.strip():
            raise RuntimeError(f"비JSON/빈 응답(status {resp.status_code}): {text[:200]}")
        return resp.json()

    try:
        data = _try(KMA_HTTPS, verify_ssl)
    except Exception as e:
        if not force_http:
            raise
        data = _try(KMA_HTTP, False)

    header = data.get("response",{}).get("header",{})
    if header.get("resultCode") and header.get("resultCode") != "00":
        raise RuntimeError(f"KMA 오류 {header.get('resultCode')}: {header.get('resultMsg')}")

    items = data.get("response",{}).get("body",{}).get("items",{}).get("item",[])
    return {"items": items, "base_date": base_date, "base_time": base_time, "nx": nx, "ny": ny}

def group_fcst_by_time(items: List[Dict]) -> Dict[str, Dict[str,str]]:
    bucket = {}
    for it in items:
        d,t = it.get("fcstDate"), it.get("fcstTime")
        if not d or not t: continue
        k = f"{d}{t}"
        cat, val = it.get("category"), it.get("fcstValue")
        if not cat: continue
        bucket.setdefault(k, {})[cat] = val
    return bucket

def sky_desc(sky: str, pty: str) -> str:
    if pty and pty != "0":
        return {"1":"비","2":"비/눈","3":"눈","4":"소나기"}.get(pty,"강수")
    return {"1":"맑음","3":"구름많음","4":"흐림"}.get(sky,"기타")

def summarize_forecast(bucket: Dict[str,Dict[str,str]], date_kst: dt.date) -> Dict:
    keys = [k for k in bucket if k.startswith(date_kst.strftime("%Y%m%d"))] or sorted(bucket)[:8]
    temps,pops,winds,hums,sky_counts,pty_counts = [],[],[],[],{},{} 
    for k in keys:
        r = bucket[k]
        if "TMP" in r:
            try: temps.append(float(r["TMP"])); 
            except: pass
        if "POP" in r:
            try: pops.append(int(r["POP"])); 
            except: pass
        if "WSD" in r:
            try: winds.append(float(r["WSD"])); 
            except: pass
        if "REH" in r:
            try: hums.append(int(r["REH"])); 
            except: pass
        s = sky_desc(r.get("SKY",""), r.get("PTY",""))
        sky_counts[s] = sky_counts.get(s,0)+1
        if r.get("PTY") and r["PTY"]!="0":
            pty_counts[r["PTY"]] = pty_counts.get(r["PTY"],0)+1
    dom = max(sky_counts, key=sky_counts.get) if sky_counts else ""
    pty_label = {"1":"비","2":"비/눈","3":"눈","4":"소나기"}.get(max(pty_counts, key=pty_counts.get), "강수") if pty_counts else None
    return {
        "date": date_kst.strftime("%Y-%m-%d"),
        "dominant_sky": dom,
        "tmin": None if not temps else round(min(temps),1),
        "tmax": None if not temps else round(max(temps),1),
        "max_pop": None if not pops else max(pops),
        "pty": pty_label,
        "wind_max": None if not winds else round(max(winds),1),
        "hum_avg": None if not hums else round(sum(hums)/len(hums),1),
    }

# ---------- LLM ----------
def build_anchor_prompt(facts: Dict, area_name: str, seconds: int, tone: str, emphasize_risk: bool) -> str:
    target_chars = max(460, int(seconds*14)); min_chars = int(target_chars*0.9)
    risk = "• 생활·안전 수칙을 1문장으로 덧붙이세요." if emphasize_risk else ""
    return f"""
역할: 당신은 대한민국 뉴스 프로그램의 앵커멘트를 쓰는 선임 작가입니다.
목표: 아래 날씨 요약(Facts)을 근거로, {seconds}초 내외 앵커 오프닝 멘트를 한국어로 작성하세요.

작성 규칙:
- 지역명은 '{area_name}', 날짜는 {facts.get('date')} 기준.
- 수치(기온·강수확률 등)는 과장 없이 구체적으로.
- 2~3문단, {min_chars}~{target_chars}자, 톤은 "{tone}".
- 리포터 서명/클로징/브릿지는 넣지 않습니다. {risk}

Facts(JSON):
{json.dumps(facts, ensure_ascii=False)}
""".strip()

def call_openai(prompt: str, model: str="gpt-4o-mini", temperature: float=0.7, api_key: str|None=None) -> str:
    from openai import OpenAI
    key = api_key or os.environ.get("OPENAI_API_KEY")
    if not key: raise RuntimeError("OPENAI_API_KEY가 없습니다.")
    client = OpenAI(api_key=key)
    out = client.chat.completions.create(
        model=model,
        messages=[{"role":"system","content":"You are a veteran Korean TV news script writer for anchor openings."},
                  {"role":"user","content":prompt}],
        temperature=temperature,
    )
    return out.choices[0].message.content.strip()

def call_gemini(prompt: str, model: str="gemini-1.5-flash", temperature: float=0.8, api_key: str|None=None) -> str:
    import google.generativeai as genai
    key = api_key or os.environ.get("GEMINI_API_KEY")
    if not key: raise RuntimeError("GEMINI_API_KEY가 없습니다.")
    genai.configure(api_key=key)
    m = genai.GenerativeModel(model)
    out = m.generate_content(prompt, generation_config={"temperature": temperature})
    return (getattr(out, "text", None) or "").strip()

def demo_anchor(facts: Dict, area_name: str, seconds: int, tone: str, emphasize_risk: bool) -> str:
    text = (f"오늘 {area_name}은 {facts.get('dominant_sky','맑음')} 전망입니다. "
            f"아침 {facts.get('tmin','')}℃, 낮 {facts.get('tmax','')}℃, "
            f"강수확률 {facts.get('max_pop','0')}%입니다. "
            "출퇴근길 대비하시고, 수분 보충과 환기를 잊지 마세요.")
    while len(text) < max(460, int(seconds*14)):
        text += " 최신 예보를 수시로 확인하시기 바랍니다."
    return text

# ---------- UI ----------
with st.sidebar:
    st.header("입력")
    area_name = st.text_input("지역명(표기)", value="전북 전주")

    @st.cache_data(ttl=3600, show_spinner=False)
    def geocode(q: str):
        url = "https://nominatim.openstreetmap.org/search"
        headers = {"User-Agent":"KMA-Anchor-Easy/1.0"}
        r = requests.get(url, params={"q":q,"format":"json","limit":1,"addressdetails":1,"countrycodes":"kr"}, headers=headers, timeout=10)
        r.raise_for_status()
        j = r.json()
        if not j: raise RuntimeError("좌표를 찾지 못했습니다.")
        return float(j[0]["lat"]), float(j[0]["lon"])

    if st.button("지역명으로 좌표 찾기") and area_name.strip():
        try:
            glat, glon = geocode(area_name.strip())
            st.session_state["lat"] = glat; st.session_state["lon"] = glon
            st.success(f"좌표 업데이트: {glat:.6f}, {glon:.6f}")
        except Exception as e:
            st.warning(f"지오코딩 실패: {e}")

    lat = st.number_input("위도(도)", value=float(st.session_state.get("lat", 35.8242)), format="%.6f")
    lon = st.number_input("경도(도)", value=float(st.session_state.get("lon", 127.1480)), format="%.6f")
    date_sel = st.date_input("대상 날짜(예보)", value=dt.datetime.now(KST).date())

    kma_key = st.text_input("KMA 서비스키(직접 입력)", type="password")
    st.session_state["KMA_KEY_SESS"] = kma_key.strip() or st.session_state.get("KMA_KEY_SESS", "")

    with st.expander("연결 고급 옵션", expanded=False):
        force_http = st.checkbox("HTTPS 실패 시 HTTP로 재시도", value=True)
        ignore_proxies = st.checkbox("환경 프록시 무시", value=True)
        skip_ssl = st.checkbox("SSL 인증서 검증 건너뛰기", value=False)
        debug_mode = st.checkbox("디버그 메시지", value=False)

# --- 요약 영역 ---
st.subheader("① 예보 요약")
try:
    k = st.session_state.get("KMA_KEY_SESS", "")
    if not k: raise RuntimeError("KMA 서비스키가 없습니다. 좌측에 입력하세요.")
    kma = fetch_kma_forecast(lat, lon, date_sel, service_key=k,
                             verify_ssl=not skip_ssl, force_http=force_http,
                             ignore_proxies=ignore_proxies, debug=debug_mode)
    grouped = group_fcst_by_time(kma["items"])
    facts = summarize_forecast(grouped, date_sel)

    sky_icon_map = {"맑음":"☀️","구름많음":"⛅","흐림":"☁️"}
    pty_icon_map = {"비":"🌧️","비/눈":"🌨️","눈":"❄️","소나기":"🌦️"}
    sky_label = facts.get("dominant_sky") or "—"
    pty_label = facts.get("pty") or "없음"
    st.markdown(f"**오늘({facts.get('date')}) · {area_name}**")
    st.caption(f"기준: {kma['base_date']} {kma['base_time']} · 격자 nx:{kma['nx']}, ny:{kma['ny']}")
    st.markdown(f"{sky_icon_map.get(sky_label,'')} {sky_label} | {'☔ 강수 없음' if pty_label=='없음' else pty_icon_map.get(pty_label,'☔')+' '+pty_label}")

    c1,c2,c3,c4,c5 = st.columns(5)
    def fmt(v,u=""): return "—" if v is None else f"{v}{u}"
    with c1: st.metric("최저", fmt(facts.get("tmin"),"℃"))
    with c2: st.metric("최고", fmt(facts.get("tmax"),"℃"))
    with c3: st.metric("강수확률", fmt(facts.get("max_pop"),"%"))
    with c4: st.metric("풍속(최대)", fmt(facts.get("wind_max")," m/s"))
    with c5: st.metric("평균습도", fmt(facts.get("hum_avg"),"%"))
except Exception as e:
    st.error(f"예보 조회 실패: {e}")
    facts = {"date": date_sel.strftime("%Y-%m-%d"), "dominant_sky":"맑음","tmin":20,"tmax":29,"max_pop":20,"pty":None,"wind_max":3.5,"hum_avg":55}
    st.info("데모 Facts로 계속 진행합니다.")

# --- 생성 영역 ---
st.subheader("② 앵커멘트 생성")
provider = st.radio("LLM 제공사", options=["OpenAI","Gemini","데모(키 없이)"], index=2, horizontal=True)
if provider=="OpenAI":
    openai_model = st.text_input("OpenAI 모델", value="gpt-4o-mini")
    openai_key = st.text_input("OpenAI 키", value=os.environ.get("OPENAI_API_KEY",""), type="password")
elif provider=="Gemini":
    gem_model = st.text_input("Gemini 모델", value="gemini-1.5-flash")
    gem_key = st.text_input("Gemini 키", value=os.environ.get("GEMINI_API_KEY",""), type="password")

seconds = st.slider("멘트 길이 목표(초)", 30, 60, 35)
tone = st.selectbox("톤/스타일", ["침착하고 단정","친근하고 담백","위기경보 중심"], index=0)
emph = st.checkbox("생활/안전 수칙 한 줄 강조", value=True)

if st.button("앵커멘트 생성", type="primary"):
    prompt = build_anchor_prompt(facts, area_name, seconds, tone, emph)
    try:
        if provider=="OpenAI":
            text = call_openai(prompt, model=openai_model, api_key=openai_key)
        elif provider=="Gemini":
            text = call_gemini(prompt, model=gem_model, api_key=gem_key)
        else:
            text = demo_anchor(facts, area_name, seconds, tone, emph)
        st.success("생성 완료!")
        st.text_area("앵커멘트", value=text, height=360)
        st.download_button(".txt로 저장", data=text.encode("utf-8"),
                           file_name=f"anchor_{facts.get('date')}_{area_name}.txt")
    except Exception as e:
        st.error(f"생성 실패: {e}")
        st.code(prompt, language="markdown")
