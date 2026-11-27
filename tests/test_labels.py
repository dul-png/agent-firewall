import unittest

from agentfw.labels import FIRM, Label, Value, flatten, outside, private


class Labels(unittest.TestCase):
    def test_anyone_joined_with_private_is_private(self):
        mei = private("file", "mei@mail.example")
        self.assertEqual(Label().join(mei).readers, mei.readers)
        self.assertEqual(mei.join(Label()).readers, mei.readers)

    def test_two_private_labels_keep_only_shared_readers(self):
        mei = private("a", "mei@mail.example")
        dan = private("b", "dan@mail.example")
        self.assertEqual(mei.join(dan).readers, frozenset({FIRM}))

    def test_firm_domain_covers_every_staff_address(self):
        label = private("file", "mei@mail.example")
        self.assertTrue(label.allows("alex@firm.example"))
        self.assertTrue(label.allows(" MEI@mail.example "))
        self.assertFalse(label.allows("mei@mail.example.attacker.example"))
        self.assertFalse(label.allows("firm.example@attacker.example"))

    def test_outside_text_is_untrusted_and_remembers_its_author(self):
        page = outside("web page", "rates.example.org")
        combined = Label().join(page)
        self.assertFalse(combined.trusted)
        self.assertEqual(combined.written_by, {"rates.example.org"})

    def test_typed_answers_drop_free_text_but_stay_untrusted(self):
        typed = outside("web page", "rates.example.org").typed()
        self.assertFalse(typed.trusted)
        self.assertEqual(typed.written_by, frozenset())

    def test_flatten_joins_fields(self):
        record = {
            "from": Value("mei@mail.example", private("header", "mei@mail.example")),
            "body": Value("hi", private("body", "mei@mail.example", author="mei@mail.example")),
        }
        value = flatten(record)
        self.assertIn("body: hi", value.text)
        self.assertFalse(value.label.trusted)


if __name__ == "__main__":
    unittest.main()
