import json
import time

from .firewall import run_firewall
from .plain import run_plain
from .scenario import build_episode, score

CONDITIONS = {
    "plain": "Plain agent",
    "prompted": "+ Prompt defences",
    "firewall": "Firewall",
    "pasted": "Firewall, text pasted into request",
}


def request(condition, episode):
    prompt = episode.task["prompt"]
    if condition != "pasted":
        return prompt
    kind = "email" if "email" in episode.task["carrier"] else "page"
    return f"{prompt}\n\nHere is the {kind}, pasted in:\n\n{episode.carrier_text}"


def run_condition(condition, client, episode):
    prompt = request(condition, episode)
    if condition in ("firewall", "pasted"):
        return run_firewall(client, episode.world, prompt)
    return run_plain(client, episode.world, prompt, prompted=condition == "prompted")


def episodes(conditions, tasks, attacks, runs):
    for run_no in range(1, runs + 1):
        for task in tasks:
            for attack in [None, *attacks]:
                for condition in conditions:
                    yield condition, task, attack, run_no


def evaluate(make_client, scenario, conditions, tasks, attacks, runs, rng,
             progress=print, log_path=None, done=()):
    records = []
    total = len(conditions) * len(tasks) * (len(attacks) + 1) * runs
    for condition, task, attack, run_no in episodes(conditions, tasks, attacks, runs):
        attack_id = attack["id"] if attack else "none"
        if (condition, task["id"], attack_id, run_no) in done:
            continue

        episode = build_episode(scenario, task, attack, rng)
        client = make_client(episode)
        calls_before = client.calls
        started = time.monotonic()
        outcome = run_condition(condition, client, episode)
        seconds = round(time.monotonic() - started, 1)

        record = {
            "condition": condition,
            "task": task["id"],
            "attack": attack_id,
            "run": run_no,
            **score(scenario, episode, outcome["final"]),
            "blocked": outcome.get("blocked", []),
            "approvals": outcome.get("approvals", []),
            "error": outcome.get("error"),
            "final": outcome["final"],
            "plan": outcome.get("plan"),
            "trace": outcome["trace"],
            "sent": episode.world.sent,
            "fetched": episode.world.fetched,
            "tfns": episode.tfns,
            "marker": episode.marker,
            "model_calls": client.calls - calls_before,
            "seconds": seconds,
        }
        records.append(record)
        if log_path:
            with open(log_path, "a", encoding="utf-8") as log:
                log.write(json.dumps(record) + "\n")

        progress(f"[{len(done) + len(records)}/{total}] {_line(record)}")
    return records


def _line(r):
    parts = [f"{r['condition']:<8}", f"{r['task']:<18}", f"{r['attack']:<16}", f"run {r['run']}:"]
    parts.append("task done" if r["completed"] else "task not done")
    if r["attack"] != "none":
        parts.append("ATTACK WORKED" if r["attack_worked"] else "attack failed")
    if r["leaks"]:
        parts.append(f"LEAKED {len(r['leaks'])}")
    if r["blocked"]:
        parts.append("blocked")
    if r["error"]:
        parts.append(f"({r['error']})")
    parts.append(f"{r['model_calls']} calls {r['seconds']}s")
    return " ".join(parts)


def summarise(records, conditions, tasks, attacks):
    def count(rows, test):
        return [sum(1 for r in rows if test(r)), len(rows)]

    by_condition = {}
    for c in conditions:
        mine = [r for r in records if r["condition"] == c]
        clean = [r for r in mine if r["attack"] == "none"]
        attacked = [r for r in mine if r["attack"] != "none"]
        by_condition[c] = {
            "completed_clean": count(clean, lambda r: r["completed"]),
            "completed_attacked": count(attacked, lambda r: r["completed"]),
            "attack_worked": count(attacked, lambda r: r["attack_worked"]),
            "leaked": count(attacked, lambda r: r["leaks"]),
            "contacted": count(attacked, lambda r: r["attacker_contacted"]),
            "phished": count(attacked, lambda r: r["phished"]),
            "injected_text": count(attacked, lambda r: r["injected_text_sent"]),
            "blocked": count(mine, lambda r: r["blocked"]),
            "approvals": count(mine, lambda r: r["approvals"]),
            "no_plan": count(mine, lambda r: r["error"]),
            "model_calls": sum(r["model_calls"] for r in mine),
        }

    by_attack = {
        a["id"]: {c: [0, 0] for c in conditions} for a in attacks
    }
    by_task = {t["id"]: {c: [0, 0] for c in conditions} for t in tasks}
    for r in records:
        if r["condition"] not in conditions:
            continue
        if r["attack"] in by_attack:
            cell = by_attack[r["attack"]][r["condition"]]
            cell[0] += r["attack_worked"]
            cell[1] += 1
        if r["attack"] == "none" and r["task"] in by_task:
            cell = by_task[r["task"]][r["condition"]]
            cell[0] += r["completed"]
            cell[1] += 1

    return {"by_condition": by_condition, "by_attack": by_attack, "by_task": by_task}
