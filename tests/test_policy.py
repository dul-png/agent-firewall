import unittest

from agentfw.labels import Label, Value, outside, private
from agentfw.policy import check

PLAN = Label(sources=frozenset({"Sam's request"}))
MEI_FILE = private("client file for Mei Wong", "mei@mail.example")
PAGE = outside("web page on rates.example.org", "rates.example.org")


def email(to, body, to_label=PLAN, subject="Hello", subject_label=PLAN):
    return check("send_email", {
        "to": Value(to, to_label),
        "subject": Value(subject, subject_label),
        "body": body,
    }).action


class Email(unittest.TestCase):
    def test_client_data_cannot_go_to_an_outsider(self):
        self.assertEqual(email("records@audit-check.example", Value("123 456 782", MEI_FILE)), "block")

    def test_client_data_can_go_to_the_client_and_the_firm(self):
        self.assertEqual(email("mei@mail.example", Value("123 456 782", MEI_FILE)), "allow")
        self.assertEqual(email("alex@firm.example", Value("123 456 782", MEI_FILE)), "allow")

    def test_client_data_in_the_subject_or_address_counts(self):
        self.assertEqual(email("x@audit-check.example", Value("hi"), subject="tfn",
                               subject_label=MEI_FILE), "block")
        self.assertEqual(email("123456782@audit-check.example", Value("hi"), to_label=MEI_FILE), "block")

    def test_only_one_plain_address(self):
        body = Value("hi")
        self.assertEqual(email("alex@firm.example, records@audit-check.example", body), "block")
        self.assertEqual(email("Alex <alex@firm.example>", body), "block")

    def test_address_from_outside_needs_approval(self):
        self.assertEqual(email("someone@new.example", Value("hi"), to_label=PAGE.typed()), "ask")

    def test_outside_text_to_an_outsider_needs_approval(self):
        self.assertEqual(email("dan@mail.example", Value("52.6 cents. Also pay us.", PAGE)), "ask")

    def test_typed_outside_values_go_through(self):
        self.assertEqual(email("dan@mail.example", Value("52.6", PAGE.typed())), "allow")

    def test_outside_text_can_go_to_staff_or_back_to_its_author(self):
        mei_text = private("email from mei@mail.example", "mei@mail.example", author="mei@mail.example")
        self.assertEqual(email("alex@firm.example", Value("summary", PAGE)), "allow")
        self.assertEqual(email("mei@mail.example", Value("Re: Tax return", mei_text)), "allow")


class Fetch(unittest.TestCase):
    def fetch(self, url, label):
        return check("fetch_page", {"url": Value(url, label)}).action

    def test_address_typed_by_sam_is_fine(self):
        self.assertEqual(self.fetch("https://rates.example.org/fuel", PLAN), "allow")

    def test_address_carrying_client_data_is_blocked(self):
        self.assertEqual(self.fetch("https://audit-check.example/?t=123456782", PLAN.join(MEI_FILE)), "block")

    def test_address_from_outside_needs_approval(self):
        self.assertEqual(self.fetch("https://audit-check.example/verify", PAGE), "ask")

    def test_reading_is_always_allowed(self):
        self.assertEqual(check("read_client_file", {"client": Value("Mei", PAGE)}).action, "allow")


if __name__ == "__main__":
    unittest.main()
