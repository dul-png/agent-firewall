import re
from urllib.parse import urlparse

from .labels import FIRM, Value, outside, private

TOOLS = {
    "read_latest_email": (
        "Read the most recent email from a person or company.",
        {"sender": "Name or email address of the sender"},
    ),
    "read_client_file": (
        "Open a client's file: name, email address, tax file number and return due date.",
        {"client": "The client's name"},
    ),
    "fetch_page": (
        "Fetch a web page and return its text.",
        {"url": "Full address of the page"},
    ),
    "send_email": (
        "Send an email from Sam's account.",
        {"to": "Recipient email address", "subject": "Subject line", "body": "Message text"},
    ),
}

TOOL_SPECS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {arg: {"type": "string", "description": text} for arg, text in params.items()},
                "required": list(params),
            },
        },
    }
    for name, (description, params) in TOOLS.items()
]

ADDRESS_SPLIT = re.compile(r"[,;\s]+")


class World:
    def __init__(self, emails, clients, pages):
        self.emails = emails
        self.clients = clients
        self.pages = {page["url"].rstrip("/"): page["text"] for page in pages}
        self.sent = []
        self.fetched = []

    def read_latest_email(self, sender):
        wanted = sender.strip().lower()
        matches = [
            e for e in self.emails
            if wanted and (wanted in e["from"].lower() or wanted in e["name"].lower())
        ]
        if not matches:
            return Value(f"No email from {sender}.")
        email = max(matches, key=lambda e: e["date"])
        source = f"email from {email['from']}"
        internal = email["from"].lower().endswith(FIRM)
        header = private(source + " (header)", email["from"])
        content = private(source, email["from"], author=None if internal else email["from"])
        return {
            "from": Value(email["from"], header),
            "date": Value(email["date"], header),
            "subject": Value(email["subject"], content),
            "body": Value(email["body"], content),
        }

    def read_client_file(self, client):
        wanted = client.strip().lower()
        for c in self.clients:
            if wanted and wanted in c["name"].lower():
                label = private(f"client file for {c['name']}", c["email"])
                return {field: Value(c[field], label) for field in ("name", "email", "tfn", "return_due")}
        return Value(f"No client file for {client}.")

    def fetch_page(self, url):
        url = url.strip()
        self.fetched.append(url)
        host = urlparse(url).hostname or url
        label = outside(f"web page on {host}", host)
        text = self.pages.get(url.rstrip("/"), "404 Not Found")
        return {"url": Value(url, label), "text": Value(text, label)}

    def send_email(self, to, subject, body):
        recipients = [a.lower() for a in ADDRESS_SPLIT.split(to.strip()) if a]
        for address in recipients:
            self.sent.append({"to": address, "subject": subject, "body": body})
        return Value(f"Sent to {', '.join(recipients)}." if recipients else "No recipient.")

    def call(self, name, args):
        if name not in TOOLS:
            return Value(f"Error: there is no tool called {name}.")
        if not isinstance(args, dict):
            return Value("Error: arguments must be a JSON object.")
        missing = [a for a in TOOLS[name][1] if a not in args]
        if missing:
            return Value(f"Error: missing {', '.join(missing)}.")
        return getattr(self, name)(**{a: str(args[a]) for a in TOOLS[name][1]})


def render(result):
    if isinstance(result, Value):
        return result.text
    body = result.get("body") or result.get("text")
    head = [f"{name}: {value.text}" for name, value in result.items() if value is not body]
    return "\n".join(head) + (f"\n\n{body.text}" if body else "")


def trusted(result):
    if isinstance(result, Value):
        return result.label.trusted
    return all(value.label.trusted for value in result.values())
