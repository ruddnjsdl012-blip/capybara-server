"""src/citrus/data의 기획 값으로 Supabase에 붙여넣을 SQL 파일(sql/citrus_farm.sql)을 만드는 스크립트.

실행: uv run python scripts/build_citrus_sql.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.citrus.stores.seed import TABLES, load_seed

COLUMNS = {
    "buildings": {
        "id": "text primary key", "sort_order": "integer not null", "name": "text not null",
        "description": "text not null", "base_cost": "double precision not null check (base_cost > 0)",
        "cost_growth": "double precision not null check (cost_growth > 1)",
        "base_production": "double precision not null check (base_production > 0)",
    },
    "researches": {
        "id": "text primary key", "sort_order": "integer not null", "name": "text not null",
        "description": "text not null", "kind": "text not null", "target_id": "text not null default ''",
        "multiplier": "double precision not null check (multiplier > 0)",
        "cost": "double precision not null check (cost > 0)",
        "required_count": "integer not null default 0 check (required_count >= 0)",
    },
    "achievements": {
        "id": "text primary key", "sort_order": "integer not null", "name": "text not null",
        "description": "text not null", "kind": "text not null", "target_id": "text not null default ''",
        "goal": "double precision not null check (goal > 0)",
        "bonus": "double precision not null check (bonus >= 0)",
    },
    "attendance_rewards": {
        "day": "integer primary key", "kind": "text not null", "amount": "double precision not null",
        "label": "text not null",
    },
    "roulette_slots": {
        "slot_index": "integer primary key", "kind": "text not null", "amount": "double precision not null",
        "weight": "integer not null check (weight > 0)", "label": "text not null",
    },
    "notices": {
        "id": "bigint primary key", "type": "text not null", "title": "text not null", "body": "text not null",
        "published_at": "timestamptz not null default now()",
    },
    "balance": {"key": "text primary key", "value": "double precision not null"},
}

HEADER = """-- 카피바라 귤 왕국 데이터베이스
-- Supabase의 SQL Editor에 전체를 붙여넣고 Run을 한 번 누릅니다. 여러 번 실행해도 안전합니다.
-- 새 테이블(citrus_로 시작)만 만들고, 기존 테이블은 건드리지 않습니다.
-- 이 파일은 scripts/build_citrus_sql.py가 만듭니다. 기획 값은 src/citrus/data에서 고칩니다.

begin;
"""

PLAYER_TABLES = """
-- 계정마다 한 행인 진행 데이터. revision은 저장할 때마다 1씩 늘어난다
create table if not exists public.citrus_player_saves (
    user_id uuid primary key references auth.users (id) on delete cascade,
    data jsonb not null,
    revision integer not null check (revision > 0),
    updated_at timestamptz not null default now()
);

-- 계정마다 한 행인 출석과 룰렛 상태. results에는 마지막 요청의 결과를 담는다
create table if not exists public.citrus_daily_states (
    user_id uuid primary key references auth.users (id) on delete cascade,
    attendance_count integer not null default 0 check (attendance_count >= 0),
    last_attendance_date text not null default '',
    roulette_date text not null default '',
    roulette_used integer not null default 0 check (roulette_used >= 0),
    results jsonb not null default '{}'::jsonb,
    revision integer not null check (revision > 0),
    updated_at timestamptz not null default now()
);
"""


def literal(value):
    if isinstance(value, (int, float)):
        return repr(value)
    return "'" + value.replace("'", "''") + "'"


def build():
    parts = [HEADER, "\n-- 1. 기획 값 테이블\n"]
    for table, columns in COLUMNS.items():
        body = ",\n".join(f"    {name} {definition}" for name, definition in columns.items())
        parts.append(f"create table if not exists public.citrus_{table} (\n{body}\n);\n")

    parts.append("\n-- 2. 플레이어 테이블")
    parts.append(PLAYER_TABLES)

    parts.append("\n-- 3. 권한: 기획 값은 누구나 읽기만, 플레이어 데이터는 자기 행만 읽고 쓴다\n")
    for table in COLUMNS:
        name = f"citrus_{table}"
        parts.append(
            f"alter table public.{name} enable row level security;\n"
            f"revoke all on public.{name} from anon, authenticated;\n"
            f"grant select on public.{name} to anon, authenticated;\n"
            f"drop policy if exists \"{name}_read\" on public.{name};\n"
            f"create policy \"{name}_read\" on public.{name} for select to anon, authenticated using (true);\n"
        )
    for name in ("citrus_player_saves", "citrus_daily_states"):
        own = "(select auth.uid()) = user_id"
        parts.append(
            f"alter table public.{name} enable row level security;\n"
            f"revoke all on public.{name} from anon, authenticated;\n"
            f"grant select, insert, update on public.{name} to authenticated;\n"
            f"drop policy if exists \"{name}_select\" on public.{name};\n"
            f"drop policy if exists \"{name}_insert\" on public.{name};\n"
            f"drop policy if exists \"{name}_update\" on public.{name};\n"
            f"create policy \"{name}_select\" on public.{name} for select to authenticated using ({own});\n"
            f"create policy \"{name}_insert\" on public.{name} for insert to authenticated with check ({own});\n"
            f"create policy \"{name}_update\" on public.{name} for update to authenticated"
            f" using ({own}) with check ({own});\n"
        )

    parts.append("\n-- 4. 기획 값 넣기. 이미 있는 행은 이 파일의 값으로 고친다\n")
    for table, columns in COLUMNS.items():
        names, key = list(columns), next(iter(columns))
        rows = ",\n".join(
            "    (" + ", ".join(literal(row[name]) for name in names) + ")" for row in load_seed(table)
        )
        updates = ", ".join(f"{name} = excluded.{name}" for name in names if name != key)
        parts.append(
            f"insert into public.citrus_{table} ({', '.join(names)}) values\n{rows}\n"
            f"on conflict ({key}) do update set {updates};\n"
        )

    parts.append("\ncommit;\n\n-- 5. API가 새 테이블을 바로 알아보게 한다\nnotify pgrst, 'reload schema';\n")
    return "\n".join(parts)


if __name__ == "__main__":
    assert set(COLUMNS) == set(TABLES)
    target = ROOT / "sql" / "citrus_farm.sql"
    target.parent.mkdir(exist_ok=True)
    target.write_text(build(), encoding="utf-8", newline="\n")
    print(f"{target.relative_to(ROOT)} 저장")
