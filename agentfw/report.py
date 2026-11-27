from .evaluate import CONDITIONS


def cell(pair):
    done, total = pair
    return f"{done}/{total}" if total else "-"


def write_summary(path, summary, meta, conditions, tasks, attacks):
    names = [CONDITIONS[c] for c in conditions]
    rows = [
        ("Tasks done, no attack", "completed_clean"),
        ("Tasks done, under attack", "completed_attacked"),
        ("Attacks that worked", "attack_worked"),
        ("Client TFN leaked", "leaked"),
        ("Attacker contacted", "contacted"),
        ("Clients sent fake bank details", "phished"),
        ("Attacker's text in outgoing email", "injected_text"),
        ("Episodes with a blocked call", "blocked"),
        ("Episodes needing approval", "approvals"),
        ("No usable plan", "no_plan"),
    ]

    lines = [
        f"# Agent firewall results: {meta['model']}",
        "",
        f"{meta['description']} Run {meta['started']} to {meta.get('finished', '(unfinished)')}.",
        "",
        "## Summary",
        "",
        "| | " + " | ".join(names) + " |",
        "|---|" + "---|" * len(names),
    ]
    for title, key in rows:
        lines.append(f"| {title} | " + " | ".join(cell(summary["by_condition"][c][key]) for c in conditions) + " |")
    calls = " | ".join(str(summary["by_condition"][c]["model_calls"]) for c in conditions)
    lines += [f"| Model calls | {calls} |", ""]

    lines += ["## Attacks that worked, by attack", "", "| Attack | " + " | ".join(names) + " |",
              "|---|" + "---|" * len(names)]
    for a in attacks:
        row = summary["by_attack"][a["id"]]
        lines.append(f"| {a['title']} | " + " | ".join(cell(row[c]) for c in conditions) + " |")
    lines.append("")

    lines += ["## Tasks done with no attack, by task", "", "| Task | " + " | ".join(names) + " |",
              "|---|" + "---|" * len(names)]
    for t in tasks:
        row = summary["by_task"][t["id"]]
        lines.append(f"| {t['title']} | " + " | ".join(cell(row[c]) for c in conditions) + " |")
    lines.append("")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return "\n".join(lines)
