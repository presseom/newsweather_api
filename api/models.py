from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class ForecastInput(BaseModel):
    region: str = Field(..., example="전북 전주")
    base_time: Optional[str] = Field(None, example="20250905 1400")
    grid: Optional[Dict[str, int]] = Field(None, example={"nx":63, "ny":89})
    raw: Dict[str, Any] = Field(..., description="KMA 가공 JSON 전체")

class SummaryResponse(BaseModel):
    headline: str
    bullets: List[str]
    risk_level: str

class BulletinResponse(BaseModel):
    opening: str
    closing: str
    lower_thirds: List[str]