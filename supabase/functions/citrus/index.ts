// 카피바라 귤 왕국 게임 서버 (Supabase Edge Function 판)
// src/citrus의 파이썬 서버와 같은 주소, 같은 규칙, 같은 응답을 쓴다. 함수 이름은 꼭 citrus로 한다.
// Verify JWT는 끈다. 가입과 기획 값은 로그인 전에 부르고, 로그인이 필요한 요청은 아래 getUser가 직접 확인한다.

type Row = Record<string, any>;
type User = { id: string; token: string };
type Daily = {
  attendance_count: number;
  last_attendance_date: string;
  roulette_date: string;
  roulette_used: number;
  results: Row;
  revision: number;
};

const TABLE_CACHE_MS = 60_000;
const KOREA_OFFSET_MS = 9 * 60 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;

// 테이블 이름과 정렬 기준
const TABLES: Record<string, string> = {
  buildings: "sort_order",
  researches: "sort_order",
  achievements: "sort_order",
  attendance_rewards: "day",
  roulette_slots: "slot_index",
  notices: "id",
  balance: "key",
};

const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, PUT, OPTIONS",
  "Access-Control-Allow-Headers": "authorization, content-type, apikey, x-client-info",
  "Access-Control-Max-Age": "3600",
};

// 게임이 알아볼 수 있는 코드와 상태 코드를 함께 담는 오류
class CitrusError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

const errors = {
  emailExists: () => new CitrusError(400, "email_exists", "이미 가입한 이메일입니다."),
  invalidCredentials: () => new CitrusError(401, "invalid_credentials", "이메일 또는 비밀번호가 올바르지 않습니다."),
  emailNotConfirmed: () =>
    new CitrusError(403, "email_not_confirmed", "가입했습니다. 보내 드린 메일을 확인한 뒤 로그인해 주세요."),
  tooManySignups: () => new CitrusError(429, "too_many_signups", "가입 요청이 너무 많습니다. 잠시 뒤 다시 해 주세요."),
  weakPassword: () => new CitrusError(400, "weak_password", "더 안전한 비밀번호로 해 주세요."),
  unauthorized: () => new CitrusError(401, "unauthorized", "로그인이 필요합니다."),
  saveConflict: () => new CitrusError(409, "save_conflict", "다른 곳에서 먼저 저장한 데이터가 있습니다."),
  invalidSave: (message: string) => new CitrusError(422, "invalid_save", message),
  alreadyClaimed: () => new CitrusError(409, "already_claimed", "오늘은 이미 받았습니다."),
  noSpins: () => new CitrusError(409, "no_spins", "오늘 돌릴 수 있는 횟수를 모두 썼습니다."),
  storeUnavailable: () => new CitrusError(503, "store_unavailable", "데이터베이스에 연결하지 못했습니다."),
  invalidRequest: (fields: string) =>
    new CitrusError(422, "invalid_request", `요청 값이 올바르지 않습니다: ${fields}`),
};

// 가입할 때 Supabase가 주는 오류 코드와, 플레이어에게 알려 줄 오류
const SIGN_UP_ERRORS: Record<string, () => CitrusError> = {
  user_already_exists: errors.emailExists,
  email_exists: errors.emailExists,
  over_email_send_rate_limit: errors.tooManySignups,
  over_request_rate_limit: errors.tooManySignups,
  weak_password: errors.weakPassword,
};


// ---------- Supabase에 요청 보내기 ----------

// 주소와 공개 키는 Supabase가 함수에 자동으로 넣어 준다. 관리자 키는 쓰지 않는다
function readKey(): string {
  const keys = Deno.env.get("SUPABASE_PUBLISHABLE_KEYS");
  if (keys) {
    const parsed = JSON.parse(keys);
    const key = parsed.default ?? Object.values(parsed)[0];
    if (key) {
      return key as string;
    }
  }
  return Deno.env.get("SUPABASE_ANON_KEY") ?? "";
}

async function callSupabase(
  method: string,
  path: string,
  options: { body?: unknown; token?: string; prefer?: string } = {},
): Promise<{ status: number; data: any }> {
  // 플레이어의 토큰을 실어야 RLS가 자기 행만 열어 준다
  const headers: Record<string, string> = { apikey: readKey(), "X-Supabase-Api-Version": "2024-01-01" };
  if (options.token) headers["Authorization"] = `Bearer ${options.token}`;
  if (options.prefer) headers["Prefer"] = options.prefer;
  if (options.body !== undefined) headers["Content-Type"] = "application/json";

  try {
    const response = await fetch(Deno.env.get("SUPABASE_URL") + path, {
      method,
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
    const text = await response.text();
    return { status: response.status, data: text ? JSON.parse(text) : null };
  } catch {
    throw errors.storeUnavailable();
  }
}

const isOk = (status: number) => status >= 200 && status < 300;

// 새 형식은 code, 옛 형식은 error_code에 오류 이름을 담는다
const authCode = (data: any): string => (typeof data?.code === "string" ? data.code : data?.error_code ?? "");


// ---------- 계정 ----------

async function register(email: string, password: string) {
  const { status, data } = await callSupabase("POST", "/auth/v1/signup", { body: { email, password } });
  if (!isOk(status)) {
    throw (SIGN_UP_ERRORS[authCode(data)] ?? errors.storeUnavailable)();
  }

  // 메일 확인이 켜져 있으면 이미 있는 이메일에도 성공처럼 답하고 identities만 비워 둔다
  const identities = (data.user ?? data).identities;
  if (Array.isArray(identities) && identities.length === 0) {
    throw errors.emailExists();
  }
}

async function login(email: string, password: string) {
  const { status, data } = await callSupabase("POST", "/auth/v1/token?grant_type=password", {
    body: { email, password },
  });
  if (!isOk(status)) {
    const code = authCode(data);
    if (code === "invalid_credentials") throw errors.invalidCredentials();
    if (code === "email_not_confirmed") throw errors.emailNotConfirmed();
    throw errors.storeUnavailable();
  }
  return toSession(data);
}

async function refresh(refreshToken: string) {
  const { status, data } = await callSupabase("POST", "/auth/v1/token?grant_type=refresh_token", {
    body: { refresh_token: refreshToken },
  });

  // 서버 장애나 요청 제한이면 로그아웃시키지 않고 다시 시도하게 한다. 나머지는 이미 썼거나 만료된 토큰이다
  if (status >= 500 || status === 429) throw errors.storeUnavailable();
  if (!isOk(status) || !data?.access_token) throw errors.unauthorized();
  return toSession(data);
}

const toSession = (data: any) => ({
  email: data.user?.email ?? "",
  access_token: data.access_token,
  refresh_token: data.refresh_token,
  expires_in: data.expires_in,
});

// 요청 헤더의 토큰으로 누가 보낸 요청인지 Supabase에 물어본다
async function getUser(request: Request): Promise<User> {
  const match = /^Bearer\s+(\S+)$/i.exec(request.headers.get("Authorization") ?? "");
  if (!match) throw errors.unauthorized();

  const { status, data } = await callSupabase("GET", "/auth/v1/user", { token: match[1] });
  if (status >= 500 || status === 429) throw errors.storeUnavailable();
  if (!isOk(status) || !data?.id) throw errors.unauthorized();
  return { id: data.id, token: match[1] };
}


// ---------- 데이터베이스 ----------

const tableCache = new Map<string, { time: number; rows: Row[] }>();

// 기획 값을 읽는다. Supabase에서 숫자를 고치면 늦어도 1분 뒤에는 반영된다
async function getTable(table: string): Promise<Row[]> {
  const cached = tableCache.get(table);
  if (cached && Date.now() - cached.time < TABLE_CACHE_MS) return cached.rows;

  const { status, data } = await callSupabase("GET", `/rest/v1/citrus_${table}?select=*&order=${TABLES[table]}.asc`);
  if (!isOk(status)) throw errors.storeUnavailable();
  tableCache.set(table, { time: Date.now(), rows: data });
  return data;
}

async function getOwnRow(user: User, table: string, columns: string): Promise<Row | null> {
  const path = `/rest/v1/${table}?select=${columns}&user_id=eq.${user.id}`;
  const { status, data } = await callSupabase("GET", path, { token: user.token });
  if (!isOk(status)) throw errors.storeUnavailable();
  return data[0] ?? null;
}

// revision이 그대로일 때만 저장한다. 다른 요청이 먼저 저장했으면 false를 돌려준다
async function putOwnRow(user: User, table: string, values: Row, expected: number, now: Date): Promise<boolean> {
  const row = { ...values, revision: expected + 1, updated_at: now.toISOString() };
  if (expected === 0) {
    // 첫 저장은 새 행을 넣는다. 23505는 다른 기기가 먼저 넣었다는 뜻이다
    const { status, data } = await callSupabase("POST", `/rest/v1/${table}`, {
      body: { ...row, user_id: user.id },
      token: user.token,
      prefer: "return=minimal",
    });
    if (isOk(status)) return true;
    if (data?.code === "23505") return false;
    throw errors.storeUnavailable();
  }

  const path = `/rest/v1/${table}?user_id=eq.${user.id}&revision=eq.${expected}&select=revision`;
  const { status, data } = await callSupabase("PATCH", path, {
    body: row,
    token: user.token,
    prefer: "return=representation",
  });
  if (!isOk(status)) throw errors.storeUnavailable();
  return data.length === 1;
}


// ---------- 요청 값 검사 ----------

const isObject = (value: unknown): value is Row => typeof value === "object" && value !== null && !Array.isArray(value);
const isInt = (value: unknown, min: number, max = Infinity) =>
  Number.isInteger(value) && (value as number) >= min && (value as number) <= max;
const isAmount = (value: unknown) => typeof value === "number" && Number.isFinite(value) && value >= 0;
const isNames = (value: unknown) => Array.isArray(value) && value.every((item) => typeof item === "string");
const isText = (value: unknown, min: number, max: number) =>
  typeof value === "string" && [...value].length >= min && [...value].length <= max;

// 진행 데이터의 기본값과 검사. 여기에 없는 이름은 저장하지 않는다
const SAVE_FIELDS: Record<string, [() => unknown, (value: unknown) => boolean]> = {
  version: [() => 1, (value) => value === 1],
  tangerines: [() => 0, isAmount],
  run_earned: [() => 0, isAmount],
  lifetime_earned: [() => 0, isAmount],
  seeds: [() => 0, (value) => isInt(value, 0)],
  buildings: [() => ({}), (value) => isObject(value) && Object.values(value).every((count) => isInt(count, 0, 100000))],
  researches: [() => [], isNames],
  achievements: [() => [], isNames],
  chapter: [() => 0, (value) => isInt(value, 0, 20)],
  cold_clicks_left: [() => 0, (value) => isInt(value, 0, 10000)],
  cold_cleared: [() => false, (value) => typeof value === "boolean"],
  clicks: [() => 0, (value) => isInt(value, 0)],
  yuzu_caught: [() => 0, (value) => isInt(value, 0)],
  rebirth_count: [() => 0, (value) => isInt(value, 0)],
  ending_count: [() => 0, (value) => isInt(value, 0)],
  run_seconds: [() => 0, isAmount],
  best_run_seconds: [() => 0, isAmount],
};

function readSave(value: unknown): Row {
  if (!isObject(value)) throw errors.invalidRequest("save");
  const save: Row = {};
  const wrong: string[] = [];
  for (const [name, [makeDefault, isValid]] of Object.entries(SAVE_FIELDS)) {
    save[name] = value[name] === undefined ? makeDefault() : value[name];
    if (!isValid(save[name])) wrong.push(`save.${name}`);
  }
  if (wrong.length > 0) throw errors.invalidRequest(wrong.join(", "));
  return save;
}

// 본문을 읽고 필드마다 검사한다. 보낸 값(비밀번호 등)은 응답에 되돌려 담지 않는다
async function readBody(request: Request, rules: Record<string, (value: unknown) => boolean>): Promise<Row> {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    throw errors.invalidRequest("body");
  }
  if (!isObject(body)) throw errors.invalidRequest("body");
  const fields = body;
  const wrong = Object.keys(rules).filter((name) => !rules[name](fields[name]));
  if (wrong.length > 0) throw errors.invalidRequest(wrong.join(", "));
  return fields;
}

const ACCOUNT_RULES = {
  email: (value: unknown) => isText(value, 1, 254) && /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value as string),
  password: (value: unknown) => isText(value, 6, 72),
};
const REFRESH_RULES = { refresh_token: (value: unknown) => isText(value, 1, 4096) };
const REWARD_RULES = { request_id: (value: unknown) => isText(value, 8, 64) };
const SAVE_RULES = { revision: (value: unknown) => isInt(value, 0), save: isObject };


// ---------- 진행 데이터 ----------

const SAVES = "citrus_player_saves";

// 진행 데이터를 읽는다. 자리를 비운 시간은 서버 시계로 재서 알려 준다
async function loadPlayer(user: User, now: Date) {
  const record = await getOwnRow(user, SAVES, "data,revision,updated_at");
  if (record === null) {
    return { save: null, revision: 0, offline_seconds: 0, server_time: now.toISOString() };
  }
  return {
    save: readSave(record.data),
    revision: record.revision,
    offline_seconds: Math.max(0, (now.getTime() - Date.parse(record.updated_at)) / 1000),
    server_time: now.toISOString(),
  };
}

// 진행 데이터를 저장한다. 게임이 본 revision이 최신일 때만 받아들인다
async function savePlayer(user: User, save: Row, revision: number, now: Date) {
  const previous = await getOwnRow(user, SAVES, "data,revision,updated_at");
  if ((previous?.revision ?? 0) !== revision) throw errors.saveConflict();

  // 줄어들 수 없는 값이 줄었으면 잘못된 데이터다
  if (previous !== null) {
    const old = readSave(previous.data);
    if (save.lifetime_earned < old.lifetime_earned * (1 - 1e-9)) {
      throw errors.invalidSave("모두 모은 귤이 줄어들 수 없습니다.");
    }
    if (save.rebirth_count < old.rebirth_count || save.ending_count < old.ending_count) {
      throw errors.invalidSave("환생과 엔딩 횟수가 줄어들 수 없습니다.");
    }
  }

  // 확인하는 사이에 다른 요청이 저장했을 수 있으므로 데이터베이스가 한 번 더 비교한다
  if (!(await putOwnRow(user, SAVES, { data: save }, revision, now))) throw errors.saveConflict();
  return { revision: revision + 1, server_time: now.toISOString() };
}


// ---------- 출석과 룰렛 ----------

const DAILY = "citrus_daily_states";
const DAILY_COLUMNS = "attendance_count,last_attendance_date,roulette_date,roulette_used,results,revision";

// 날짜는 한국 시간 자정에 바뀐다. 플레이어 기기의 시계는 믿지 않는다
const koreanDate = (now: Date) => new Date(now.getTime() + KOREA_OFFSET_MS).toISOString().slice(0, 10);
const secondsToTomorrow = (now: Date) => Math.floor((DAY_MS - ((now.getTime() + KOREA_OFFSET_MS) % DAY_MS)) / 1000);

async function getDaily(user: User): Promise<Daily> {
  const row = await getOwnRow(user, DAILY, DAILY_COLUMNS);
  return (row as Daily | null) ?? {
    attendance_count: 0,
    last_attendance_date: "",
    roulette_date: "",
    roulette_used: 0,
    results: {},
    revision: 0,
  };
}

async function dailySpins(): Promise<number> {
  const row = (await getTable("balance")).find((item) => item.key === "roulette_daily_spins");
  if (!row) throw errors.storeUnavailable();
  return Math.trunc(row.value);
}

const usedToday = (record: Daily, now: Date) => (record.roulette_date === koreanDate(now) ? record.roulette_used : 0);

function describe(record: Daily, spins: number, now: Date) {
  return {
    today: koreanDate(now),
    attendance_count: record.attendance_count,
    can_claim_attendance: record.last_attendance_date !== koreanDate(now),
    spins_left: Math.max(0, spins - usedToday(record, now)),
    seconds_to_tomorrow: secondsToTomorrow(now),
  };
}

// 같은 request_id로 다시 온 요청이면 처음에 준 결과를 돌려준다
function repeatedResult(record: Daily, kind: string, requestId: string) {
  const result = record.results?.[kind];
  return result && result.request_id === requestId ? result.response : null;
}

// 오늘의 출석 보상을 준다. 무엇을 줄지는 서버의 보상표가 정한다
async function claimAttendance(user: User, requestId: string, now: Date) {
  const record = await getDaily(user);
  const repeated = repeatedResult(record, "attendance", requestId);
  if (repeated) return repeated;
  if (record.last_attendance_date === koreanDate(now)) throw errors.alreadyClaimed();

  const rewards = await getTable("attendance_rewards");
  const index = record.attendance_count % rewards.length;
  const changed = {
    ...record,
    attendance_count: record.attendance_count + 1,
    last_attendance_date: koreanDate(now),
  };
  return commitReward(user, record, changed, "attendance", requestId, index, rewards[index], now);
}

// 룰렛을 돌린다. 결과는 서버가 가중치대로 뽑고, 게임은 받은 칸에 멈추는 연출만 한다
async function spinRoulette(user: User, requestId: string, now: Date) {
  const record = await getDaily(user);
  const repeated = repeatedResult(record, "roulette", requestId);
  if (repeated) return repeated;

  const used = usedToday(record, now);
  if (used >= (await dailySpins())) throw errors.noSpins();

  const slots = await getTable("roulette_slots");
  const index = pickWeighted(slots.map((slot) => slot.weight));
  const changed = { ...record, roulette_date: koreanDate(now), roulette_used: used + 1 };
  return commitReward(user, record, changed, "roulette", requestId, index, slots[index], now);
}

function pickWeighted(weights: number[]): number {
  const total = weights.reduce((sum, weight) => sum + weight, 0);
  let point = (crypto.getRandomValues(new Uint32Array(1))[0] / 2 ** 32) * total;
  for (let index = 0; index < weights.length; index++) {
    point -= weights[index];
    if (point < 0) return index;
  }
  return weights.length - 1;
}

async function commitReward(
  user: User,
  before: Daily,
  after: Daily,
  kind: string,
  requestId: string,
  index: number,
  row: Row,
  now: Date,
) {
  const response = {
    reward: { kind: row.kind, amount: row.amount, label: row.label },
    index,
    daily: describe(after, await dailySpins(), now),
  };

  // 결과까지 한 행에 함께 저장해, 응답이 사라져도 같은 요청에 같은 답을 줄 수 있다
  const { revision: _revision, ...values } = after;
  const results = { ...after.results, [kind]: { request_id: requestId, response } };
  if (!(await putOwnRow(user, DAILY, { ...values, results }, before.revision, now))) {
    // 동시에 온 다른 요청이 먼저 처리됐다. 같은 요청의 재시도였으면 그 결과를 돌려준다
    const repeated = repeatedResult(await getDaily(user), kind, requestId);
    if (repeated) return repeated;
    throw errors.saveConflict();
  }
  return response;
}


// ---------- 주소 연결 ----------

async function readSpecs() {
  const names = ["buildings", "researches", "achievements", "attendance_rewards", "roulette_slots", "balance"];
  const tables = await Promise.all(names.map(getTable));
  const specs: Row = Object.fromEntries(names.map((name, index) => [name, tables[index]]));
  specs.balance = Object.fromEntries(specs.balance.map((row: Row) => [row.key, row.value]));
  return specs;
}

const ROUTES: Record<string, (request: Request, now: Date) => Promise<unknown>> = {
  "GET /citrus/health": async () => {
    await getTable("balance");
    return { status: "ok", store: "supabase" };
  },
  "GET /citrus/specs": () => readSpecs(),
  "GET /citrus/notices": async () => ({ notices: [...(await getTable("notices"))].reverse() }),
  "POST /citrus/auth/register": async (request) => {
    const { email, password } = await readBody(request, ACCOUNT_RULES);
    await register(email, password);
    return login(email, password);
  },
  "POST /citrus/auth/login": async (request) => {
    const { email, password } = await readBody(request, ACCOUNT_RULES);
    return login(email, password);
  },
  "POST /citrus/auth/refresh": async (request) => refresh((await readBody(request, REFRESH_RULES)).refresh_token),
  "GET /citrus/player": async (request, now) => loadPlayer(await getUser(request), now),
  "PUT /citrus/player": async (request, now) => {
    const user = await getUser(request);
    const body = await readBody(request, SAVE_RULES);
    return savePlayer(user, readSave(body.save), body.revision, now);
  },
  "GET /citrus/daily": async (request, now) => describe(await getDaily(await getUser(request)), await dailySpins(), now),
  "POST /citrus/daily/attendance": async (request, now) => {
    const user = await getUser(request);
    return claimAttendance(user, (await readBody(request, REWARD_RULES)).request_id, now);
  },
  "POST /citrus/daily/roulette": async (request, now) => {
    const user = await getUser(request);
    return spinRoulette(user, (await readBody(request, REWARD_RULES)).request_id, now);
  },
};

const reply = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { ...CORS_HEADERS, "Content-Type": "application/json; charset=utf-8" },
  });

Deno.serve(async (request: Request) => {
  // itch.io의 게임이 부르기 전에 브라우저가 먼저 허용 여부를 물어본다
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: CORS_HEADERS });
  }

  const path = new URL(request.url).pathname.replace(/^\/functions\/v1/, "").replace(/\/+$/, "");
  const route = ROUTES[`${request.method} ${path}`];
  if (!route) return reply(404, { code: "not_found", message: "없는 주소입니다." });

  try {
    return reply(200, await route(request, new Date()));
  } catch (error) {
    if (error instanceof CitrusError) return reply(error.status, { code: error.code, message: error.message });
    console.error(error);
    return reply(500, { code: "server_error", message: "서버에서 오류가 났습니다." });
  }
});
