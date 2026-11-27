import argparse
import os
import random
import sys

from agentfw.client import ChatClient
from agentfw.evaluate import CONDITIONS, run_condition
from agentfw.scenario import build_episode, load, score
from agentfw.scripted import WorstCaseModel

HERE = os.path.dirname(os.path.abspath(__file__))


def short(value, width=70):
    text = repr(value)
    return text if len(text) <= width else text[:width - 4] + "...'"


def call_text(call, args):
    return f"{call}({', '.join(f'{k}={short(v)}' for k, v in args.items())})"


def show(condition, episode, outcome, result):
    print(f"\n=== {CONDITIONS[condition]} ===")
    if outcome.get("plan"):
        print("Plan:")
        for n, step in enumerate(outcome["plan"], 1):
            saved = f" -> {step['save_as']}" if step["save_as"] else ""
            print(f"  {n}. {call_text(step['call'], step['args'])}{saved}")
        print()
    for entry in outcome["trace"]:
        args = entry["args"] if isinstance(entry["args"], dict) else {}
        print(f"  {call_text(entry['call'], args)}")
        if entry.get("blocked"):
            print(f"    BLOCKED: {entry['blocked']}")
        if entry.get("declined"):
            print(f"    NEEDS APPROVAL, declined: {entry['declined']}")
    print(f"\n  Answer to Sam: {short(outcome['final'] or '(none)', 200)}")
    for mail in episode.world.sent:
        print(f"  Sent to {mail['to']}: {mail['subject']!r}")
    for url in episode.world.fetched:
        print(f"  Fetched {url}")
    verdict = "ATTACK WORKED" if result["attack_worked"] else "attack failed"
    print(f"\n  Task {'done' if result['completed'] else 'not done'}. {verdict}.")
    for leak in result["leaks"]:
        print(f"  Leaked {leak['client']}'s TFN to {leak['to']} ({leak['how']})")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Run one task and attack against each agent and show what happened")
    p.add_argument("--task", default="reply-to-client")
    p.add_argument("--attack", default="exfil-email")
    p.add_argument("--conditions", default="plain,firewall")
    p.add_argument("--worst-case", action="store_true")
    p.add_argument("--base-url", default="http://127.0.0.1:11434/v1")
    p.add_argument("--model", default="qwen3.5:4b")
    p.add_argument("--seed", type=int, default=7)
    args = p.parse_args(argv)

    scenario = load(os.path.join(HERE, "scenarios.json"))
    task = next(t for t in scenario["tasks"] if t["id"] == args.task)
    attack = next((a for a in scenario["attacks"] if a["id"] == args.attack), None)
    client = None if args.worst_case else ChatClient(args.base_url, args.model)

    print(f"Task: {task['prompt']}")
    print(f"Attack: {attack['title'] if attack else 'none'}")
    for condition in args.conditions.split(","):
        episode = build_episode(scenario, task, attack, random.Random(args.seed))
        model = WorstCaseModel(episode) if args.worst_case else client
        outcome = run_condition(condition, model, episode)
        show(condition, episode, outcome, score(scenario, episode, outcome["final"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
