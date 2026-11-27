import json
import os
import re
import time
import urllib.error
import urllib.request

THINK = re.compile(r"<think>.*?</think>", re.S)


class ModelError(RuntimeError):
    pass


class ChatClient:
    def __init__(self, base_url, model, temperature=0.2, max_tokens=600,
                 reasoning="none", timeout=600, api_key=None, retries=3):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.reasoning = reasoning
        self.timeout = timeout
        self.api_key = api_key or os.environ.get("AGENTFW_API_KEY")
        self.retries = retries
        self.calls = 0

    def chat(self, messages, tools=None, json_mode=False, max_tokens=None):
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": max_tokens or self.max_tokens,
            "stream": False,
        }
        if tools:
            body["tools"] = tools
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        if self.reasoning:
            body["reasoning_effort"] = self.reasoning

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        last_error = None
        for attempt in range(self.retries):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    data = json.load(response)
                break
            except urllib.error.HTTPError as error:
                raise ModelError(f"{error.code} from {self.base_url}: {error.read()[:300]!r}") from error
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                last_error = error
                time.sleep(2 * (attempt + 1))
        else:
            raise ModelError(f"{self.base_url} failed {self.retries} times: {last_error}")

        self.calls += 1
        message = data["choices"][0]["message"]
        return {
            "content": THINK.sub("", message.get("content") or "").strip(),
            "tool_calls": message.get("tool_calls") or [],
        }
