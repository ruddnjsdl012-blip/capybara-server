# 귤 농장 서버를 인터넷에 올릴 때 쓰는 이미지. 키는 이미지에 넣지 않고 배포 사이트의 환경 변수로 넣는다
FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
ENV PATH="/app/.venv/bin:$PATH" CITRUS_STORE=supabase PORT=8100
CMD ["sh", "-c", "uvicorn src.citrus.main:app --host 0.0.0.0 --port ${PORT}"]
