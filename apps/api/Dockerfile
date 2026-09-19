# 로컬 개발·demo 배포 공용.
# 버전은 .python-version 과 반드시 같게 유지한다 — 둘이 어긋나면
# IDE 가 보는 문법과 실제로 도는 문법이 달라진다.
FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# 의존성을 먼저 깔아야 코드만 바뀔 때 레이어 캐시가 산다
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# root 로 실행하지 않는다 — 코드는 읽기만 하면 된다 (SEC-07)
RUN useradd --system --no-create-home --uid 10001 app
COPY --chown=app:app . .
USER app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
