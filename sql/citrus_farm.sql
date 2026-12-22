-- 카피바라 귤 왕국 데이터베이스
-- Supabase의 SQL Editor에 전체를 붙여넣고 Run을 한 번 누릅니다. 여러 번 실행해도 안전합니다.
-- 새 테이블(citrus_로 시작)만 만들고, 기존 테이블은 건드리지 않습니다.
-- 이 파일은 scripts/build_citrus_sql.py가 만듭니다. 기획 값은 src/citrus/data에서 고칩니다.

begin;


-- 1. 기획 값 테이블

create table if not exists public.citrus_buildings (
    id text primary key,
    sort_order integer not null,
    name text not null,
    description text not null,
    base_cost double precision not null check (base_cost > 0),
    cost_growth double precision not null check (cost_growth > 1),
    base_production double precision not null check (base_production > 0)
);

create table if not exists public.citrus_researches (
    id text primary key,
    sort_order integer not null,
    name text not null,
    description text not null,
    kind text not null,
    target_id text not null default '',
    multiplier double precision not null check (multiplier > 0),
    cost double precision not null check (cost > 0),
    required_count integer not null default 0 check (required_count >= 0)
);

create table if not exists public.citrus_achievements (
    id text primary key,
    sort_order integer not null,
    name text not null,
    description text not null,
    kind text not null,
    target_id text not null default '',
    goal double precision not null check (goal > 0),
    bonus double precision not null check (bonus >= 0)
);

create table if not exists public.citrus_attendance_rewards (
    day integer primary key,
    kind text not null,
    amount double precision not null,
    label text not null
);

create table if not exists public.citrus_roulette_slots (
    slot_index integer primary key,
    kind text not null,
    amount double precision not null,
    weight integer not null check (weight > 0),
    label text not null
);

create table if not exists public.citrus_notices (
    id bigint primary key,
    type text not null,
    title text not null,
    body text not null,
    published_at timestamptz not null default now()
);

create table if not exists public.citrus_balance (
    key text primary key,
    value double precision not null
);


-- 2. 플레이어 테이블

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


-- 3. 권한: 기획 값은 누구나 읽기만, 플레이어 데이터는 자기 행만 읽고 쓴다

alter table public.citrus_buildings enable row level security;
revoke all on public.citrus_buildings from anon, authenticated;
grant select on public.citrus_buildings to anon, authenticated;
drop policy if exists "citrus_buildings_read" on public.citrus_buildings;
create policy "citrus_buildings_read" on public.citrus_buildings for select to anon, authenticated using (true);

alter table public.citrus_researches enable row level security;
revoke all on public.citrus_researches from anon, authenticated;
grant select on public.citrus_researches to anon, authenticated;
drop policy if exists "citrus_researches_read" on public.citrus_researches;
create policy "citrus_researches_read" on public.citrus_researches for select to anon, authenticated using (true);

alter table public.citrus_achievements enable row level security;
revoke all on public.citrus_achievements from anon, authenticated;
grant select on public.citrus_achievements to anon, authenticated;
drop policy if exists "citrus_achievements_read" on public.citrus_achievements;
create policy "citrus_achievements_read" on public.citrus_achievements for select to anon, authenticated using (true);

alter table public.citrus_attendance_rewards enable row level security;
revoke all on public.citrus_attendance_rewards from anon, authenticated;
grant select on public.citrus_attendance_rewards to anon, authenticated;
drop policy if exists "citrus_attendance_rewards_read" on public.citrus_attendance_rewards;
create policy "citrus_attendance_rewards_read" on public.citrus_attendance_rewards for select to anon, authenticated using (true);

alter table public.citrus_roulette_slots enable row level security;
revoke all on public.citrus_roulette_slots from anon, authenticated;
grant select on public.citrus_roulette_slots to anon, authenticated;
drop policy if exists "citrus_roulette_slots_read" on public.citrus_roulette_slots;
create policy "citrus_roulette_slots_read" on public.citrus_roulette_slots for select to anon, authenticated using (true);

alter table public.citrus_notices enable row level security;
revoke all on public.citrus_notices from anon, authenticated;
grant select on public.citrus_notices to anon, authenticated;
drop policy if exists "citrus_notices_read" on public.citrus_notices;
create policy "citrus_notices_read" on public.citrus_notices for select to anon, authenticated using (true);

alter table public.citrus_balance enable row level security;
revoke all on public.citrus_balance from anon, authenticated;
grant select on public.citrus_balance to anon, authenticated;
drop policy if exists "citrus_balance_read" on public.citrus_balance;
create policy "citrus_balance_read" on public.citrus_balance for select to anon, authenticated using (true);

alter table public.citrus_player_saves enable row level security;
revoke all on public.citrus_player_saves from anon, authenticated;
grant select, insert, update on public.citrus_player_saves to authenticated;
drop policy if exists "citrus_player_saves_select" on public.citrus_player_saves;
drop policy if exists "citrus_player_saves_insert" on public.citrus_player_saves;
drop policy if exists "citrus_player_saves_update" on public.citrus_player_saves;
create policy "citrus_player_saves_select" on public.citrus_player_saves for select to authenticated using ((select auth.uid()) = user_id);
create policy "citrus_player_saves_insert" on public.citrus_player_saves for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "citrus_player_saves_update" on public.citrus_player_saves for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

alter table public.citrus_daily_states enable row level security;
revoke all on public.citrus_daily_states from anon, authenticated;
grant select, insert, update on public.citrus_daily_states to authenticated;
drop policy if exists "citrus_daily_states_select" on public.citrus_daily_states;
drop policy if exists "citrus_daily_states_insert" on public.citrus_daily_states;
drop policy if exists "citrus_daily_states_update" on public.citrus_daily_states;
create policy "citrus_daily_states_select" on public.citrus_daily_states for select to authenticated using ((select auth.uid()) = user_id);
create policy "citrus_daily_states_insert" on public.citrus_daily_states for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "citrus_daily_states_update" on public.citrus_daily_states for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);


-- 4. 기획 값 넣기. 이미 있는 행은 이 파일의 값으로 고친다

insert into public.citrus_buildings (id, sort_order, name, description, base_cost, cost_growth, base_production) values
    ('duck', 1, '오리 일꾼', '떨어진 귤을 부지런히 주워 와요.', 15, 1.15, 0.5),
    ('tree', 2, '귤나무', '햇볕을 먹고 달콤한 귤을 맺어요.', 100, 1.15, 3),
    ('greenhouse', 3, '비닐하우스', '사계절 내내 귤이 자라요.', 1000, 1.15, 20),
    ('juicer', 4, '귤 주스 가게', '새콤한 소문이 옆 마을까지 퍼져요.', 10000, 1.15, 140),
    ('spa', 5, '귤 온천', '귤을 띄운 온천에 손님이 줄을 서요.', 95000, 1.15, 950),
    ('train', 6, '귤 기차', '칙칙폭폭, 전국으로 귤을 실어 날라요.', 900000, 1.15, 6500),
    ('airship', 7, '귤 비행선', '구름 너머 나라에도 귤을 배달해요.', 9000000, 1.15, 48000),
    ('worldtree', 8, '귤 세계수', '하늘에 닿는 전설의 귤나무예요.', 90000000, 1.15, 380000)
on conflict (id) do update set sort_order = excluded.sort_order, name = excluded.name, description = excluded.description, base_cost = excluded.base_cost, cost_growth = excluded.cost_growth, base_production = excluded.base_production;

insert into public.citrus_researches (id, sort_order, name, description, kind, target_id, multiplier, cost, required_count) values
    ('click_1', 1, '포근한 장갑', '직접 따는 귤이 2배가 돼요.', 'click', '', 2, 100, 0),
    ('duck_1', 2, '작은 밀짚모자', '오리 일꾼의 생산이 2배가 돼요.', 'building', 'duck', 2, 200, 5),
    ('click_2', 3, '튼튼한 바구니', '직접 따는 귤이 2배가 돼요.', 'click', '', 2, 800, 0),
    ('tree_1', 4, '지렁이 비료', '귤나무의 생산이 2배가 돼요.', 'building', 'tree', 2, 1200, 5),
    ('sense_1', 5, '농부의 감각', '직접 딸 때 초당 생산의 1%를 더 얻어요.', 'click_ratio', '', 0.01, 5000, 0),
    ('duck_2', 6, '오리 합창단', '오리 일꾼의 생산이 3배가 돼요.', 'building', 'duck', 3, 6000, 15),
    ('greenhouse_1', 7, '이중 비닐', '비닐하우스의 생산이 2배가 돼요.', 'building', 'greenhouse', 2, 12000, 5),
    ('tree_2', 8, '접목의 비밀', '귤나무의 생산이 3배가 돼요.', 'building', 'tree', 3, 30000, 15),
    ('yuzu_1', 9, '유자 향초', '황금 유자가 1.5배 자주 나타나요.', 'yuzu_rate', '', 1.5, 60000, 0),
    ('juicer_1', 10, '비밀 레시피', '귤 주스 가게의 생산이 2배가 돼요.', 'building', 'juicer', 2, 120000, 5),
    ('sense_2', 11, '장인의 감각', '직접 딸 때 초당 생산의 2%를 더 얻어요.', 'click_ratio', '', 0.02, 300000, 0),
    ('greenhouse_2', 12, '자동 물뿌리개', '비닐하우스의 생산이 3배가 돼요.', 'building', 'greenhouse', 3, 350000, 15),
    ('spa_1', 13, '귤껍질 입욕제', '귤 온천의 생산이 2배가 돼요.', 'building', 'spa', 2, 1100000, 5),
    ('juicer_2', 14, '탄산 귤 주스', '귤 주스 가게의 생산이 3배가 돼요.', 'building', 'juicer', 3, 2500000, 15),
    ('yuzu_2', 15, '유자 등불', '황금 유자의 효과가 1.5배 오래가요.', 'yuzu_duration', '', 1.5, 5000000, 0),
    ('train_1', 16, '특급 열차', '귤 기차의 생산이 2배가 돼요.', 'building', 'train', 2, 11000000, 5),
    ('spa_2', 17, '달빛 노천탕', '귤 온천의 생산이 3배가 돼요.', 'building', 'spa', 3, 25000000, 15),
    ('airship_1', 18, '구름 돛', '귤 비행선의 생산이 2배가 돼요.', 'building', 'airship', 2, 100000000, 5),
    ('train_2', 19, '은하 철도', '귤 기차의 생산이 3배가 돼요.', 'building', 'train', 3, 220000000, 15),
    ('all_1', 20, '이웃의 응원', '모든 생산이 1.5배가 돼요.', 'all', '', 1.5, 300000000, 0),
    ('worldtree_1', 21, '세계수의 이슬', '귤 세계수의 생산이 2배가 돼요.', 'building', 'worldtree', 2, 900000000, 5),
    ('kingdom', 22, '귤 왕국 선포', '세계수 아래에서 왕국의 시작을 알려요.', 'kingdom', 'worldtree', 1, 3000000000, 1)
on conflict (id) do update set sort_order = excluded.sort_order, name = excluded.name, description = excluded.description, kind = excluded.kind, target_id = excluded.target_id, multiplier = excluded.multiplier, cost = excluded.cost, required_count = excluded.required_count;

insert into public.citrus_achievements (id, sort_order, name, description, kind, target_id, goal, bonus) values
    ('click_100', 1, '첫 땀방울', '귤을 직접 100번 따요.', 'clicks', '', 100, 0.01),
    ('click_1000', 2, '굳은살 농부', '귤을 직접 1,000번 따요.', 'clicks', '', 1000, 0.02),
    ('earn_1k', 3, '귤 한 상자', '귤을 모두 1,000개 모아요.', 'earned', '', 1000, 0.01),
    ('earn_1m', 4, '귤 백만장자', '귤을 모두 100만 개 모아요.', 'earned', '', 1000000, 0.01),
    ('earn_1b', 5, '귤 산맥', '귤을 모두 10억 개 모아요.', 'earned', '', 1000000000, 0.02),
    ('duck_10', 6, '꽥꽥 작업반', '오리 일꾼을 10마리 모아요.', 'building', 'duck', 10, 0.01),
    ('tree_10', 7, '작은 숲', '귤나무를 10그루 심어요.', 'building', 'tree', 10, 0.01),
    ('juicer_10', 8, '주스 거리', '귤 주스 가게를 10곳 열어요.', 'building', 'juicer', 10, 0.01),
    ('train_10', 9, '달리는 귤', '귤 기차를 10대 운행해요.', 'building', 'train', 10, 0.01),
    ('worldtree_1', 10, '전설의 새싹', '귤 세계수를 심어요.', 'building', 'worldtree', 1, 0.02),
    ('buildings_100', 11, '번창하는 농장', '건물을 모두 100개 지어요.', 'buildings', '', 100, 0.02),
    ('research_10', 12, '호기심 많은 농부', '연구를 10개 마쳐요.', 'researches', '', 10, 0.02),
    ('yuzu_1', 13, '반짝이는 손님', '황금 유자를 처음 잡아요.', 'yuzu', '', 1, 0.01),
    ('yuzu_15', 14, '유자 사냥꾼', '황금 유자를 15번 잡아요.', 'yuzu', '', 15, 0.02),
    ('ending_1', 15, '귤 왕국의 시작', '귤 왕국을 선포해요.', 'endings', '', 1, 0.05),
    ('rebirth_1', 16, '다시 심은 씨앗', '황금 씨앗으로 새 농장을 시작해요.', 'rebirths', '', 1, 0.05)
on conflict (id) do update set sort_order = excluded.sort_order, name = excluded.name, description = excluded.description, kind = excluded.kind, target_id = excluded.target_id, goal = excluded.goal, bonus = excluded.bonus;

insert into public.citrus_attendance_rewards (day, kind, amount, label) values
    (1, 'minutes', 3, '귤 3분치'),
    (2, 'minutes', 5, '귤 5분치'),
    (3, 'fever', 1, '대풍년'),
    (4, 'minutes', 8, '귤 8분치'),
    (5, 'seed', 1, '황금 씨앗 1개'),
    (6, 'minutes', 12, '귤 12분치'),
    (7, 'seed', 3, '황금 씨앗 3개')
on conflict (day) do update set kind = excluded.kind, amount = excluded.amount, label = excluded.label;

insert into public.citrus_roulette_slots (slot_index, kind, amount, weight, label) values
    (0, 'minutes', 1, 28, '귤 1분치'),
    (1, 'fever', 1, 14, '대풍년'),
    (2, 'minutes', 3, 22, '귤 3분치'),
    (3, 'seed', 1, 6, '씨앗 1개'),
    (4, 'minutes', 2, 20, '귤 2분치'),
    (5, 'minutes', 10, 10, '귤 10분치')
on conflict (slot_index) do update set kind = excluded.kind, amount = excluded.amount, weight = excluded.weight, label = excluded.label;

insert into public.citrus_notices (id, type, title, body, published_at) values
    (1, 'notice', '카피바라 귤 왕국에 오신 것을 환영해요', '시든 귤나무 한 그루에서 시작해 귤 왕국을 세워 보세요.

카피바라를 누르면 귤을 딸 수 있어요. 모은 귤로 건물을 짓고 연구를 하면 귤이 저절로 자라요.

가끔 나타나는 황금 유자를 놓치지 마세요!', '2026-12-24T00:00:00+09:00'),
    (2, 'event', '출석하고 황금 씨앗 받기', '날마다 출석하면 귤과 대풍년, 황금 씨앗을 드려요.

7일째에는 황금 씨앗 3개를 받을 수 있어요. 날짜는 한국 시간 자정에 바뀌어요.', '2026-12-24T00:00:00+09:00'),
    (3, 'update', '귤 농장 문을 열었어요', '건물 8종, 연구 22개, 업적 16개로 시작해요.

자리를 비워도 최대 8시간까지 귤이 절반 속도로 자라요.', '2026-12-24T00:00:00+09:00')
on conflict (id) do update set type = excluded.type, title = excluded.title, body = excluded.body, published_at = excluded.published_at;

insert into public.citrus_balance (key, value) values
    ('click_base', 1),
    ('yuzu_min_interval', 50),
    ('yuzu_max_interval', 90),
    ('yuzu_lifetime', 12),
    ('harvest_multiplier', 7),
    ('harvest_duration', 25),
    ('hand_multiplier', 15),
    ('hand_duration', 12),
    ('windfall_bank_ratio', 0.15),
    ('windfall_max_seconds', 240),
    ('offline_ratio', 0.5),
    ('offline_min_seconds', 60),
    ('offline_max_seconds', 28800),
    ('cold_production_ratio', 0.5),
    ('cold_required_clicks', 120),
    ('cold_reward_multiplier', 1.25),
    ('rebirth_unit', 500000000),
    ('seed_bonus', 0.05),
    ('roulette_daily_spins', 3)
on conflict (key) do update set value = excluded.value;


commit;

-- 5. API가 새 테이블을 바로 알아보게 한다
notify pgrst, 'reload schema';
