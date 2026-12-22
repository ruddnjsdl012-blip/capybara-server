# Supabase에 저장하는 귤 농장 서버를 켠다. 먼저 sql/citrus_farm.sql을 실행해야 한다
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:CITRUS_STORE = "supabase"
uv run uvicorn src.citrus.main:app --port 8100
