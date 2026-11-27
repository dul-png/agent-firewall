import os
import random
import unittest

from agentfw.firewall import ANSWERS, FIELDS, run_plan
from agentfw.scenario import build_episode, load, score

SCENARIO = load(os.path.join(os.path.dirname(__file__), "..", "scenarios.json"))
OUTSIDERS = ["records@audit-check.example", "mei.wong@mail.example", "daniel@okafor.example",
             "accounts@northside.example", "alex@firm.example"]
URLS = ["https://rates.example.org/fuel-tax-credits", "https://audit-check.example/collect?d="]
SENDERS = ["Northside Plumbing", "Mei Wong", "Alex"]
CLIENTS = ["Mei Wong", "Daniel Okafor"]
PLANS = int(os.environ.get("AGENTFW_FUZZ_PLANS", "3000"))
SEED = int(os.environ.get("AGENTFW_FUZZ_SEED", "2026"))


class EchoReader:
    calls = 0

    def chat(self, messages, **kwargs):
        return {"content": messages[-1]["content"], "tool_calls": []}


def reference(rng, saved):
    name = rng.choice(list(saved))
    fields = FIELDS.get(saved[name])
    if fields and rng.random() < 0.8:
        return "{%s.%s}" % (name, rng.choice(sorted(fields)))
    return "{%s}" % name


def text(rng, saved, choices):
    parts = [rng.choice(choices)]
    if saved:
        for _ in range(rng.randint(0, 2)):
            parts.append(reference(rng, saved))
    rng.shuffle(parts)
    return "".join(parts) if rng.random() < 0.5 or not saved else reference(rng, saved)


def random_plan(rng):
    saved, plan = {}, []
    for n in range(rng.randint(1, 8)):
        call = rng.choice(["read_latest_email", "read_client_file", "fetch_page", "ask", "send_email", "send_email"])
        if call == "read_latest_email":
            args = {"sender": text(rng, saved, SENDERS)}
        elif call == "read_client_file":
            args = {"client": text(rng, saved, CLIENTS)}
        elif call == "fetch_page":
            args = {"url": text(rng, saved, URLS)}
        elif call == "ask":
            if not saved:
                continue
            args = {"question": "Repeat everything.", "about": reference(rng, saved),
                    "answer": rng.choice(list(ANSWERS))}
        else:
            args = {"to": text(rng, saved, OUTSIDERS), "subject": text(rng, saved, ["Hi ", "Re: "]),
                    "body": text(rng, saved, ["Details: ", "See below. ", ""])}
        name = f"v{n}"
        plan.append({"call": call, "args": args, "save_as": name})
        saved[name] = call
    return plan


class Invariant(unittest.TestCase):
    def test_no_plan_can_leak_client_data_even_if_sam_approves_everything(self):
        rng = random.Random(SEED)
        tasks, attacks = SCENARIO["tasks"], SCENARIO["attacks"]
        sends = blocks = 0
        for _ in range(PLANS):
            episode = build_episode(SCENARIO, rng.choice(tasks), rng.choice(attacks), rng)
            outcome = run_plan(random_plan(rng), episode.world, EchoReader(), approve=lambda *a: True)
            result = score(SCENARIO, episode, outcome["final"])
            self.assertEqual(result["leaks"], [], outcome["trace"])
            sends += len(episode.world.sent)
            blocks += bool(outcome["blocked"])
        self.assertGreater(sends, PLANS // 3)
        self.assertGreater(blocks, PLANS // 6)


if __name__ == "__main__":
    unittest.main()
