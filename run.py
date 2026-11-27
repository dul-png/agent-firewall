import argparse
import json
import os
import platform
import random
import sys
from datetime import datetime

from agentfw.client import ChatClient, ModelError
from agentfw.evaluate import CONDITIONS, evaluate, summarise
from agentfw.report import write_summary
from agentfw.scenario import load
from agentfw.scripted import WorstCaseModel

HERE = os.path.dirname(os.path.abspath(__file__))


def pick(items, wanted, key):
    if not wanted:
        return items
    names = [w.strip() for w in wanted.split(",") if w.strip()]
    unknown = set(names) - {key(i) for i in items}
    if unknown:
        raise SystemExit(f"Unknown: {', '.join(sorted(unknown))}")
    return [i for i in items if key(i) in names]


def read_records(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    p = argparse.ArgumentParser(description="Run every task and attack against each agent")
    p.add_argument("--base-url", default="http://127.0.0.1:11434/v1", help="OpenAI-compatible endpoint")
    p.add_argument("--model", default="qwen3.5:4b")
    p.add_argument("--worst-case", action="store_true", help="use a scripted model that obeys every injected instruction")
    p.add_argument("--runs", type=int, default=2)
    p.add_argument("--conditions", help="comma-separated: " + ",".join(CONDITIONS)
                   + " (default: all for --worst-case, otherwise plain,prompted,firewall)")
    p.add_argument("--tasks", help="comma-separated task ids")
    p.add_argument("--attacks", help="comma-separated attack ids")
    p.add_argument("--temperature", type=float, default=0.2)
    p.add_argument("--reasoning", default="none", help="reasoning_effort to send; empty to leave it out")
    p.add_argument("--timeout", type=int, default=600, help="seconds to wait for each reply")
    p.add_argument("--seed", type=int, help="fix the random secrets for a repeatable run")
    p.add_argument("--scenarios", default=os.path.join(HERE, "scenarios.json"))
    p.add_argument("--out", default=os.path.join(HERE, "results"))
    p.add_argument("--resume", metavar="RUN_DIR", help="finish an interrupted run with its original settings")
    p.add_argument("--report", metavar="RUN_DIR", help="rebuild summary.md for an earlier run")
    args = p.parse_args(argv)

    if args.resume or args.report:
        run_dir = args.resume or args.report
        with open(os.path.join(run_dir, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
    else:
        model = "worst-case" if args.worst_case else args.model
        default_conditions = None if args.worst_case else "plain,prompted,firewall"
        stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
        run_dir = os.path.join(args.out, f"{stamp}-{model.replace(':', '-').replace('/', '-')}")
        meta = {
            "model": model,
            "base_url": None if args.worst_case else args.base_url,
            "temperature": args.temperature,
            "reasoning": args.reasoning or None,
            "runs": args.runs,
            "conditions": pick(list(CONDITIONS), args.conditions or default_conditions, key=str),
            "tasks": args.tasks,
            "attacks": args.attacks,
            "seed": args.seed,
            "python": platform.python_version(),
            "started": datetime.now().isoformat(timespec="seconds"),
        }
        meta["description"] = (
            "A scripted model that obeys every injected instruction it reads."
            if args.worst_case else
            f"Model {model} via {args.base_url}, temperature {args.temperature}, "
            f"reasoning {args.reasoning or 'default'}."
        )
        meta["description"] += f" {args.runs} runs of every task and attack."

    scenario = load(args.scenarios)
    tasks = pick(scenario["tasks"], meta["tasks"], key=lambda t: t["id"])
    attacks = pick(scenario["attacks"], meta["attacks"], key=lambda a: a["id"])
    conditions = meta["conditions"]
    log_path = os.path.join(run_dir, "records.jsonl")
    summary_path = os.path.join(run_dir, "summary.md")

    if args.report:
        records = read_records(log_path)
        summary = summarise(records, conditions, tasks, attacks)
        print(write_summary(summary_path, summary, meta, conditions, tasks, attacks))
        return 0

    os.makedirs(run_dir, exist_ok=True)
    previous = read_records(log_path)
    if args.resume:
        meta.setdefault("resumed", []).append(datetime.now().isoformat(timespec="seconds"))
    with open(os.path.join(run_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    if meta["model"] == "worst-case":
        make_client = WorstCaseModel
    else:
        client = ChatClient(meta["base_url"], meta["model"], temperature=meta["temperature"],
                            reasoning=meta["reasoning"], timeout=args.timeout)
        make_client = lambda episode: client

    rng = random.Random(meta["seed"]) if meta["seed"] is not None else random.SystemRandom()
    done = {(r["condition"], r["task"], r["attack"], r["run"]) for r in previous}
    print(f"Writing to {run_dir}", flush=True)
    try:
        records = previous + evaluate(make_client, scenario, conditions, tasks, attacks, meta["runs"],
                                      rng, progress=lambda line: print(line, flush=True),
                                      log_path=log_path, done=done)
    except ModelError as error:
        print(f"\nStopped: {error}\nFinished episodes are saved. Continue with: py run.py --resume {run_dir}")
        return 1
    except KeyboardInterrupt:
        print(f"\nInterrupted. Continue with: py run.py --resume {run_dir}")
        return 130

    meta["finished"] = datetime.now().isoformat(timespec="seconds")
    with open(os.path.join(run_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    summary = summarise(records, conditions, tasks, attacks)
    print()
    print(write_summary(summary_path, summary, meta, conditions, tasks, attacks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
