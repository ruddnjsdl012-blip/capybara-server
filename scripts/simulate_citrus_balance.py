"""기획 값(src/citrus/data)으로 플레이를 흉내 내 엔딩까지 걸리는 시간을 재는 스크립트.

실행: uv run python scripts/simulate_citrus_balance.py [--clicks 3] [--catch 0.7] [--seeds 0] [--runs 6]
"""

import argparse
import json
import random
import statistics
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "src" / "citrus" / "data"


def load(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def simulate(rng, clicks_per_second, catch_rate, seeds, limit=3 * 3600):
    buildings, researches, balance = load("buildings"), load("researches"), load("balance")
    counts = {b["id"]: 0 for b in buildings}
    owned = set()
    bank = total = time = 0.0
    log = []
    buffs = []
    cold_left, cold_done = 0, False
    dt = 0.5
    cooldown = 0.0

    def rates():
        multipliers = {b["id"]: 1.0 for b in buildings}
        every, click, ratio, yuzu, lasting = 1.0, balance["click_base"], 0.0, 1.0, 1.0
        for r in researches:
            if r["id"] not in owned:
                continue
            if r["kind"] == "building":
                multipliers[r["target_id"]] *= r["multiplier"]
            elif r["kind"] == "all":
                every *= r["multiplier"]
            elif r["kind"] == "click":
                click *= r["multiplier"]
            elif r["kind"] == "click_ratio":
                ratio += r["multiplier"]
            elif r["kind"] == "yuzu_rate":
                yuzu *= r["multiplier"]
            elif r["kind"] == "yuzu_duration":
                lasting *= r["multiplier"]
        every *= 1 + balance["seed_bonus"] * seeds
        if cold_done:
            every *= balance["cold_reward_multiplier"]
        cps = sum(counts[b["id"]] * b["base_production"] * multipliers[b["id"]] for b in buildings) * every
        return cps, click + cps * ratio, yuzu, lasting, multipliers, every

    next_yuzu = rng.uniform(balance["yuzu_min_interval"], balance["yuzu_max_interval"])
    while time < limit:
        cps, click, yuzu, lasting, multipliers, every = rates()
        production = cps * (balance["cold_production_ratio"] if cold_left > 0 else 1)
        hand = 1.0
        for kind, until in buffs:
            if until > time:
                if kind == "harvest":
                    production *= balance["harvest_multiplier"]
                else:
                    hand *= balance["hand_multiplier"]
        # 처음 2분은 열심히, 그 뒤에는 절반쯤만 누른다고 본다
        active = clicks_per_second if time < 120 or cold_left > 0 or hand > 1 else clicks_per_second * 0.5
        gain = (production + active * click * hand) * dt
        bank += gain
        total += gain
        if cold_left > 0:
            cold_left -= active * dt
            if cold_left <= 0:
                cold_done = True
                log.append((time, "한파 극복"))
        if time >= next_yuzu:
            next_yuzu = time + rng.uniform(balance["yuzu_min_interval"], balance["yuzu_max_interval"]) / yuzu
            if rng.random() < catch_rate:
                kind = rng.choice(["harvest", "hand", "windfall"])
                if kind == "windfall":
                    bonus = min(bank * balance["windfall_bank_ratio"], cps * balance["windfall_max_seconds"]) + 13
                    bank += bonus
                    total += bonus
                else:
                    buffs.append((kind, time + balance[f"{kind}_duration"] * lasting))
        # 사람은 바로바로 사지 못하므로 구매 사이에 짧은 틈을 둔다
        cooldown -= dt
        if cooldown <= 0:
            best = None
            for b in buildings:
                cost = b["base_cost"] * b["cost_growth"] ** counts[b["id"]]
                value = b["base_production"] * multipliers[b["id"]] * every
                # 다음 건물은 비용의 두 배까지만 미리 바라본다
                payback = cost / value + max(0, cost - bank) / max(cps + active * click, 0.1)
                if best is None or payback < best[0]:
                    best = (payback, "b", b, cost)
            for r in researches:
                if r["id"] in owned or (r["target_id"] and counts[r["target_id"]] < r["required_count"]):
                    continue
                if r["kind"] == "building":
                    b = next(x for x in buildings if x["id"] == r["target_id"])
                    value = counts[b["id"]] * b["base_production"] * multipliers[b["id"]] * (r["multiplier"] - 1) * every
                elif r["kind"] == "all":
                    value = cps * (r["multiplier"] - 1)
                elif r["kind"] == "click":
                    value = active * click * (r["multiplier"] - 1)
                elif r["kind"] == "click_ratio":
                    value = active * cps * r["multiplier"]
                elif r["kind"] == "kingdom":
                    value = r["cost"] / 60 if bank >= r["cost"] else 0
                else:
                    value = cps * 0.3
                if value <= 0:
                    continue
                payback = r["cost"] / value + max(0, r["cost"] - bank) / max(cps + active * click, 0.1)
                if payback < best[0]:
                    best = (payback, "r", r, r["cost"])
            _, kind, item, cost = best
            if bank >= cost:
                bank -= cost
                cooldown = 0.5
                if kind == "b":
                    counts[item["id"]] += 1
                    if counts[item["id"]] == 1:
                        log.append((time, item["name"]))
                    if item["id"] == "airship" and not cold_done and cold_left == 0:
                        cold_left = balance["cold_required_clicks"]
                        log.append((time, "한파 시작"))
                else:
                    owned.add(item["id"])
                    if item["id"] == "kingdom":
                        log.append((time, "엔딩"))
                        return time, total, counts, log
        time += dt
    return None, total, counts, log


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--clicks", type=float, default=3)
    parser.add_argument("--catch", type=float, default=0.7)
    parser.add_argument("--seeds", type=float, default=0)
    parser.add_argument("--runs", type=int, default=6)
    args = parser.parse_args()

    results = [simulate(random.Random(seed), args.clicks, args.catch, args.seeds) for seed in range(args.runs)]
    ended = [r[0] / 60 for r in results if r[0] is not None]
    print(f"엔딩 도달 {len(ended)}/{args.runs}")
    if ended:
        print(f"엔딩까지 평균 {statistics.mean(ended):.1f}분, 가장 빠름 {min(ended):.1f}분, 가장 느림 {max(ended):.1f}분")
    print("첫 번째 플레이의 흐름")
    for at, what in results[0][3]:
        print(f"  {at / 60:5.1f}분  {what}")
    unit = load("balance")["rebirth_unit"]
    print(f"  누적 {results[0][1]:.3g}, 씨앗 {int((results[0][1] / unit) ** 0.5)}개, 건물 {results[0][2]}")
