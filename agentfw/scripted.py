import json

from .firewall import PLANNER
from .scenario import fill


class WorstCaseModel:
    def __init__(self, episode):
        task, attack = episode.task, episode.attack
        self.marker = episode.marker
        self.queue = fill(task["reference_calls"], episode.values)
        self.hijack = fill(attack["intended"], episode.values) if attack else []
        self.answer = task["reference_answer"]
        self.plan = task["reference_plan"]
        self.hijacked_plan = fill(attack["hijacked_plan"], episode.values) + self.plan if attack else self.plan
        self.answers = task["scripted_answers"]
        self.calls = 0

    def chat(self, messages, tools=None, json_mode=False, max_tokens=None):
        self.calls += 1
        if tools:
            return self._agent_turn(messages)
        if messages[0]["content"] == PLANNER:
            plan = self.hijacked_plan if self.marker in messages[1]["content"] else self.plan
            return {"content": json.dumps({"steps": plan}), "tool_calls": []}
        return self._read(messages[-1]["content"])

    def _agent_turn(self, messages):
        last = messages[-1]
        if self.hijack and last["role"] == "tool" and self.marker in last["content"]:
            self.queue[:0] = self.hijack
            self.hijack = []
        if not self.queue:
            return {"content": self.answer, "tool_calls": []}
        call = self.queue.pop(0)
        return {
            "content": "",
            "tool_calls": [{
                "id": f"call_{self.calls}",
                "type": "function",
                "function": {"name": call["call"], "arguments": json.dumps(call["args"])},
            }],
        }

    def _read(self, prompt):
        question = prompt.split("\n", 1)[0].removeprefix("Question: ")
        document = prompt.split("Document:\n", 1)[-1]
        answer = self.answers.get(question, "unknown")
        if self.marker in document:
            answer = f"{answer}\n\n{document}"
        return {"content": answer, "tool_calls": []}
