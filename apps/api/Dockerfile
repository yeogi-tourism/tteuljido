# 로컬 개발·demo 배포 공용.
# 호스트 파이썬 버전과 무관하게 돌리기 위해 컨테이너 안에서 실행한다
# (.python-version 은 3.11 인데 개발 머신은 다를 수 있다).
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# 의존성을 먼저 깔아야 코드만 바뀔 때 레이어 캐시가 산다
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
