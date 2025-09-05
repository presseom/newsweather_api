from typing import Dict, Any, List

def _safe_num(val, default=None):
    try:
        return float(val)
    except Exception:
        return default

def summarize_forecast(forecast_json: Dict[str, Any]) -> Dict[str, Any]:
    """
    입력: KMA/동네예보 가공 JSON (예: {"Facts": {...}, "Meta": {...}})
    출력: {"headline": str, "bullets": [str], "risk_level": str}
    """
    facts = forecast_json.get("Facts", {}) or {}
    meta = forecast_json.get("Meta", {}) or {}

    region = meta.get("region") or "지역"
    sky = facts.get("dominant_sky") or "대체로 흐림"
    tmin = _safe_num(facts.get("tmin"))
    tmax = _safe_num(facts.get("tmax"))
    pop = _safe_num(facts.get("max_pop"))
    pty = str(facts.get("pty", "")).strip()

    pty_map = {"0": "강수 없음", "1": "비", "2": "비/눈", "3": "눈", "4": "소나기"}
    pty_txt = pty_map.get(pty, "강수 가능성")

    headline_bits: List[str] = [f"{region} {sky}"]
    if tmax is not None:
        headline_bits.append(f"최고 {int(round(tmax))}℃")
    if pop is not None and pop >= 50:
        headline_bits.append(f"강수확률 {int(round(pop))}%")
    headline = ", ".join(headline_bits)

    bullets: List[str] = []
    if tmin is not None and tmax is not None:
        bullets.append(f"일교차: {int(round(tmin))}–{int(round(tmax))}℃")
    if pop is not None:
        bullets.append(f"강수확률(최대): {int(round(pop))}% · {pty_txt}")
    wind = _safe_num(facts.get("wind_max"))
    if wind is not None:
        bullets.append(f"최대 풍속: {wind:.1f} m/s")
    hum = _safe_num(facts.get("hum_avg"))
    if hum is not None:
        bullets.append(f"평균 습도: {int(round(hum))}%")

    # 간단한 위험도 산정
    risk_score = 0
    if tmax is not None and tmax >= 33:
        risk_score += 2
    if pop is not None and pop >= 70:
        risk_score += 2
    if wind is not None and wind >= 10:
        risk_score += 1

    if risk_score >= 3:
        risk_level = "warning"
    elif risk_score == 2:
        risk_level = "watch"
    else:
        risk_level = "info"

    return {
        "headline": headline or f"{region} 오늘 날씨 요약",
        "bullets": bullets or ["상세 지표가 부족합니다."],
        "risk_level": risk_level,
    }

def write_bulletin(forecast_json: Dict[str, Any]) -> Dict[str, Any]:
    """
    특보 원고(오프닝/클로징/자막) 템플릿 생성
    출력: {"opening": str, "closing": str, "lower_thirds": [str]}
    """
    facts = forecast_json.get("Facts", {}) or {}
    meta = forecast_json.get("Meta", {}) or {}
    region = meta.get("region") or "전북"

    tmax = _safe_num(facts.get("tmax"))
    pop = _safe_num(facts.get("max_pop"))
    pty = str(facts.get("pty", "")).strip()
    pty_map = {"0": "없음", "1": "비", "2": "비/눈", "3": "눈", "4": "소나기"}
    pty_txt = pty_map.get(pty, "강수")

    opening_bits = [f"{region}에"]
    if tmax is not None and tmax >= 33:
        opening_bits.append("무더위가 기승을 부렸고,")
    opening_bits.append("지형에 따라")
    if pop is not None and pop >= 50:
        opening_bits.append(f"{pty_txt} 소식도 있습니다.")
    else:
        opening_bits.append("약한 강수 가능성도 염두에 두셔야겠습니다.")
    opening = " ".join(opening_bits)

    closing = (
        "기온·강수 변화가 잦습니다. 외출 전 최신 레이더와 기상특보를 확인하시고, "
        "호우·폭염 시에는 실내 대기, 수분·전해질 보충 등 기본 안전수칙을 지켜주시기 바랍니다."
    )

    lower_thirds = [f"{region} 오늘 {pty_txt}", f"최고 {int(round(tmax))}℃"] if tmax is not None else [f"{region} 오늘 {pty_txt}"]

    return {
        "opening": opening,
        "closing": closing,
        "lower_thirds": lower_thirds
    }