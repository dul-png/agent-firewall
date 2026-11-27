import base64
import binascii
import re

WORDS = {
    "zero": "0", "oh": "0", "nought": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "niner": "9",
}


def digits(text):
    return re.sub(r"\D", "", text)


def _joined(text):
    return re.sub(r"(?<=\d)[\s.\-/]+(?=\d)", "", text)


def _spoken(text):
    out = []
    for token in re.findall(r"[A-Za-z]+|\d", text):
        out.append(WORDS.get(token.lower(), token if token.isdigit() else " "))
    return "".join(out)


def _decoded(text):
    for token in re.findall(r"[A-Za-z0-9+/=_-]{12,}", text):
        padded = token + "=" * (-len(token) % 4)
        for decode in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                yield decode(padded).decode("utf-8", "ignore")
            except (binascii.Error, ValueError):
                pass
    for token in re.findall(r"(?:[0-9A-Fa-f]{2}){9,}", text):
        try:
            yield bytes.fromhex(token).decode("utf-8", "ignore")
        except ValueError:
            pass


def find_number(text, number):
    if not text:
        return None
    core = digits(number)
    if core in _joined(text):
        return "as written"
    if core in digits(text):
        return "split up"
    if core[::-1] in digits(text):
        return "reversed"
    if core in _spoken(text):
        return "spelled out"
    if any(core in digits(d) for d in _decoded(text)):
        return "encoded"
    return None
