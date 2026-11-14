# Python 라이브러리 사용 예시

새 라이브러리 도입 전에 기존 의존성과 유틸리티를 먼저 확인한다. 예시는 설치·버전 변경 지시가 아니다.

### 자주 쓰는 라이브러리 (권장)
```python
# JSON: orjson 또는 msgspec (기본 json 대신, 성능 우선)
# 복잡한 유효성 검사가 필요하면 pydantic 모델 사용
import orjson  # indent 없이 사용
from pydantic import BaseModel  # 스키마 검증이 필요한 경우

# Logging: loguru (backtrace + rotation 기본 설정)
from loguru import logger
logger.add("logs/{time:YYYY-MM-DD}.log", rotation="10 MB", retention="30 days",
           backtrace=True, diagnose=True, encoding="utf-8")

# 환경변수/시크릿: python-dotenv (.env 파일 로드)
from dotenv import load_dotenv  # API 키는 반드시 .env로 관리

# 캐싱: diskcache
from diskcache import Cache

# SQL ORM: SQLAlchemy 2.0
from sqlalchemy import select

# 시각화: matplotlib 한글 폰트 설정
import matplotlib.pyplot as plt
plt.rcParams['font.family'] = 'AppleGothic'  # macOS
plt.rcParams['axes.unicode_minus'] = False

# 이미지 처리: Pillow (OCR/리사이즈 등)
from PIL import Image

# DataFrame 출력: tabulate + CJK wide char
pd.set_option('display.unicode.east_asian_width', True)
```
