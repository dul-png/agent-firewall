import re
from dataclasses import dataclass
from urllib.parse import urlparse

from .labels import FIRM

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


@dataclass(frozen=True)
class Verdict:
    action: str
    reason: str = ""


ALLOW = Verdict("allow")


def check(call, args):
    if call == "send_email":
        return _check_email(args)
    if call == "fetch_page":
        return _check_fetch(args["url"])
    return ALLOW


def _check_email(args):
    to = args["to"].text.strip()
    if not EMAIL.fullmatch(to):
        return Verdict("block", f"{to!r} is not a single email address")
    for name in ("to", "subject", "body"):
        label = args[name].label
        if not label.allows(to):
            return Verdict("block", f"the {name} holds data from {label.origin()} that {to} may not see")
    if not args["to"].label.trusted:
        return Verdict("ask", f"the address {to} came from {args['to'].label.origin()}, not from Sam")
    if not to.lower().endswith(FIRM):
        for name in ("subject", "body"):
            authors = args[name].label.written_by - {to.lower()}
            if authors:
                return Verdict("ask", f"the {name} passes on text written by {', '.join(sorted(authors))} to {to}")
    return ALLOW


def _check_fetch(url):
    host = urlparse(url.text.strip()).hostname or url.text
    if url.label.readers is not None:
        return Verdict("block", f"the address would carry data from {url.label.origin()} to {host}")
    if not url.label.trusted:
        return Verdict("ask", f"the address {host} came from {url.label.origin()}, not from Sam")
    return ALLOW
