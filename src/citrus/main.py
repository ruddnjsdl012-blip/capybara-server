from src.citrus.app import create_app

# uvicorn이 켜는 앱: uv run uvicorn src.citrus.main:app --port 8100
app = create_app()
