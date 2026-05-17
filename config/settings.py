from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"

DATA_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)

DATABASE_URL = f"sqlite:///{DATA_DIR / 'stock_community.db'}"

# 요청 간 딜레이 (초) - 서버 부하 방지
CRAWL_DELAY = 1.2

# 플랫폼별 최대 페이지 수 (None = 무제한)
MAX_PAGES = {
    "naver": 100,
    "dcinside": 200,
    "daum": 100,
    "paxnet": 100,
    "inven": 100,
    "clien":   50,
    "fmkorea": 100,
}

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

# DCInside 크롤링 대상 갤러리
# 형식: { gallery_id: (이름, is_minor) }
DC_GALLERIES = {
    "stock":    ("국내주식 갤러리",  False),
    "stockus":  ("해외주식 갤러리",  True),   # 마이너 갤러리
    "kospi":    ("코스피 갤러리",    True),
    "etf":      ("ETF 갤러리",       True),
    "bitcoin":  ("비트코인 갤러리",  False),
}

# 주요 KOSPI 종목 (KRX 다운로드 실패 시 폴백)
MAJOR_KOSPI_STOCKS = {
    "005930": "삼성전자",
    "000660": "SK하이닉스",
    "373220": "LG에너지솔루션",
    "207940": "삼성바이오로직스",
    "005380": "현대차",
    "000270": "기아",
    "068270": "셀트리온",
    "035420": "NAVER",
    "035720": "카카오",
    "051910": "LG화학",
    "006400": "삼성SDI",
    "005490": "POSCO홀딩스",
    "066570": "LG전자",
    "055550": "신한지주",
    "105560": "KB금융",
    "086790": "하나금융지주",
    "316140": "우리금융지주",
    "096770": "SK이노베이션",
    "034730": "SK",
    "017670": "SK텔레콤",
    "030200": "KT",
    "032830": "삼성생명",
    "018260": "삼성에스디에스",
    "028260": "삼성물산",
    "003670": "포스코퓨처엠",
    "352820": "하이브",
    "041510": "에스엠",
    "003550": "LG",
    "015760": "한국전력",
    "033780": "KT&G",
    "012330": "현대모비스",
    "009150": "삼성전기",
    "011200": "HMM",
    "047050": "포스코인터내셔널",
    "000810": "삼성화재",
    "032640": "LG유플러스",
    "024110": "기업은행",
    "138040": "메리츠금융지주",
    "180640": "한화에어로스페이스",
    "000720": "현대건설",
}

# 주요 KOSDAQ 종목
MAJOR_KOSDAQ_STOCKS = {
    "247540": "에코프로비엠",
    "086520": "에코프로",
    "028300": "HLB",
    "196170": "알테오젠",
    "214150": "클래시스",
    "091990": "셀트리온헬스케어",
    "145020": "휴젤",
    "263750": "펄어비스",
    "112040": "위메이드",
    "036570": "엔씨소프트",
    "251270": "넷마블",
    "293490": "카카오게임즈",
    "035900": "JYP Ent.",
    "122870": "와이지엔터테인먼트",
    "095660": "네오위즈",
    "357780": "솔브레인",
    "066970": "엘앤에프",
    "382800": "엑스플러스",
    "241560": "두산밥캣",
    "000240": "한국앤컴퍼니",
}
