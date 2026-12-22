# 데이터베이스 없이 내 컴퓨터의 파일에 저장하며 귤 농장 서버를 켠다 (개발용)
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:CITRUS_STORE = "local"
uv run uvicorn src.citrus.main:app --port 8100
