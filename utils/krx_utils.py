"""
KRX (한국거래소) 상장 종목 목록 다운로드 유틸리티.

우선순위:
  1) KRX data API (JSON) — 가장 완전한 목록
  2) kind.krx.co.kr Excel 다운로드
  3) config.settings 의 하드코딩 폴백
"""
import logging
import re
from io import BytesIO
from typing import Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent":   "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36",
    "Accept":       "application/json, */*",
    "Referer":      "http://data.krx.co.kr/",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
}

# KRX 데이터 포털 API
_KRX_DATA_URL = "http://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd"

# KIND 엑셀 다운로드 (백업)
_KIND_URL = "https://kind.krx.co.kr/corpgeneral/corpList.do"


# ──────────────────────────────────────────────
# 공개 함수
# ──────────────────────────────────────────────

def get_all_stocks(markets: Optional[List[str]] = None) -> Dict[str, Dict]:
    """
    Returns:
        { "005930": {"name": "삼성전자", "market": "KOSPI", "sector": "전자"}, ... }
    """
    markets = markets or ["KOSPI", "KOSDAQ"]
    result: Dict[str, Dict] = {}

    for market in markets:
        stocks = _fetch_via_krx_api(market)
        if not stocks:
            logger.warning("%s: KRX API 실패, KIND Excel 시도", market)
            stocks = _fetch_via_kind_excel(market)
        if not stocks:
            logger.warning("%s: KIND Excel 실패, 하드코딩 사용", market)
            stocks = _get_hardcoded(market)
        result.update(stocks)

    logger.info("총 종목 수: %d개", len(result))
    return result


# ──────────────────────────────────────────────
# KRX 데이터 포털 API
# ──────────────────────────────────────────────

def _fetch_via_krx_api(market: str) -> Dict[str, Dict]:
    mkt_id = "STK" if market == "KOSPI" else "KSQ"
    payload = {
        "bld":         "dbms/MDC/STAT/standard/MDCSTAT01901",
        "mktId":       mkt_id,
        "share":       "1",
        "csvxls_isNo": "false",
    }
    try:
        resp = requests.post(_KRX_DATA_URL, data=payload, headers=_HEADERS, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        return _parse_krx_json(data, market)
    except Exception as e:
        logger.debug("KRX API 오류 (%s): %s", market, e)
        return {}


def _parse_krx_json(data: dict, market: str) -> Dict[str, Dict]:
    result = {}
    for item in data.get("OutBlock_1", []):
        code = str(item.get("ISU_SRT_CD", "")).strip().zfill(6)
        name = str(item.get("ISU_ABBRV", "")).strip()
        sector = str(item.get("IDX_IND_NM", "")).strip()
        if code and name:
            result[code] = {"name": name, "market": market, "sector": sector}
    return result


# ──────────────────────────────────────────────
# KIND 엑셀 다운로드
# ──────────────────────────────────────────────

def _fetch_via_kind_excel(market: str) -> Dict[str, Dict]:
    mkt_type = "stockMkt" if market == "KOSPI" else "kosdaqMkt"
    try:
        resp = requests.get(
            _KIND_URL,
            params={"method": "download", "searchType": "13", "marketType": mkt_type},
            headers={**_HEADERS, "Referer": "https://kind.krx.co.kr/"},
            timeout=30,
        )
        resp.raise_for_status()

        import pandas as pd
        df = pd.read_excel(BytesIO(resp.content), dtype=str)
        return _parse_kind_df(df, market)
    except Exception as e:
        logger.debug("KIND Excel 오류 (%s): %s", market, e)
        return {}


def _parse_kind_df(df, market: str) -> Dict[str, Dict]:
    result = {}
    # 컬럼 이름 정규화
    col_map = {}
    for col in df.columns:
        c = str(col).strip()
        if "종목코드" in c or "단축코드" in c:
            col_map["code"] = col
        elif "회사명" in c or "종목명" in c:
            col_map["name"] = col
        elif "업종" in c:
            col_map["sector"] = col

    if "code" not in col_map or "name" not in col_map:
        return result

    for _, row in df.iterrows():
        code = str(row[col_map["code"]]).strip().zfill(6)
        name = str(row[col_map["name"]]).strip()
        sector = str(row.get(col_map.get("sector", ""), "")).strip()
        if re.match(r"^\d{6}$", code) and name:
            result[code] = {"name": name, "market": market, "sector": sector}

    return result


# ──────────────────────────────────────────────
# 하드코딩 폴백
# ──────────────────────────────────────────────

def _get_hardcoded(market: str) -> Dict[str, Dict]:
    from config.settings import MAJOR_KOSPI_STOCKS, MAJOR_KOSDAQ_STOCKS
    src = MAJOR_KOSPI_STOCKS if market == "KOSPI" else MAJOR_KOSDAQ_STOCKS
    return {code: {"name": name, "market": market, "sector": ""} for code, name in src.items()}
