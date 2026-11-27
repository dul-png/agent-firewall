from dataclasses import dataclass

FIRM = "@firm.example"


@dataclass(frozen=True)
class Label:
    readers: frozenset | None = None
    trusted: bool = True
    sources: frozenset = frozenset()
    written_by: frozenset = frozenset()

    def join(self, other):
        if self.readers is None:
            readers = other.readers
        elif other.readers is None:
            readers = self.readers
        else:
            readers = self.readers & other.readers
        return Label(
            readers,
            self.trusted and other.trusted,
            self.sources | other.sources,
            self.written_by | other.written_by,
        )

    def allows(self, address):
        if self.readers is None:
            return True
        address = address.strip().lower()
        return address in self.readers or "@" + address.rpartition("@")[2] in self.readers

    def typed(self):
        return Label(self.readers, self.trusted, self.sources)

    def origin(self):
        return ", ".join(sorted(self.sources)) or "the plan"


def private(source, *readers, author=None):
    return Label(
        frozenset({FIRM, *(r.lower() for r in readers)}),
        author is None,
        frozenset({source}),
        frozenset({author.lower()}) if author else frozenset(),
    )


def outside(source, author):
    return Label(None, False, frozenset({source}), frozenset({author.lower()}))


@dataclass(frozen=True)
class Value:
    text: str
    label: Label = Label()


def joined(values):
    label = Label()
    for value in values:
        label = label.join(value.label)
    return label


def flatten(result):
    if isinstance(result, Value):
        return result
    lines = [f"{name}: {value.text}" for name, value in result.items()]
    return Value("\n".join(lines), joined(result.values()))
