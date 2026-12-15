import re
from collections import defaultdict
from pathlib import Path

CONTENT_DIR = Path("content")
WIP_FILE = CONTENT_DIR / "Entwuerfe.md"
UNFINISHED_TAG = "unfinished"


def parse_frontmatter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    data = {"title": "", "tags": []}
    in_tags = False
    for line in parts[1].splitlines():
        stripped = line.strip()
        if stripped.startswith("title:"):
            in_tags = False
            data["title"] = stripped.split(":", 1)[1].strip().strip('"').strip("'")
        elif stripped.startswith("tags:"):
            in_tags = True
            inline = stripped.split(":", 1)[1].strip()
            if inline.startswith("[") and inline.endswith("]"):
                data["tags"].extend(
                    [t.strip().strip('"').strip("'") for t in inline[1:-1].split(",") if t.strip()]
                )
                in_tags = False
        elif in_tags and stripped.startswith("-"):
            tag = stripped[1:].strip().strip('"').strip("'")
            if tag:
                data["tags"].append(tag)
        elif stripped and not stripped.startswith("#"):
            in_tags = False
    return data


def detect_missing(text: str) -> list[str]:
    missing = []
    if "`/.../`" in text or "**...**" in text:
        missing.append("Aussprache")
    if re.search(r"-\s+\*\*Wortfamilie:\*\*\s*$", text, re.MULTILINE):
        missing.append("Wortfamilie")
    if re.search(r"-\s+\*\*Herkunft:\*\*\s*$", text, re.MULTILINE):
        missing.append("Herkunft")
    if re.search(r"-\s+\*\*Pronunciation Breakdown:\*\*\s*$", text, re.MULTILINE):
        missing.append("Pronunciation Breakdown")
    if re.search(r"-\s+\*\*Etymology & (?:Cognate|Term Origin):\*\*\s*$", text, re.MULTILINE):
        missing.append("Etymology")
    return missing


def main():
    grouped = defaultdict(list)
    total = 0

    for md_file in sorted(CONTENT_DIR.rglob("*.md")):
        if (
            md_file.name.lower() == "index.md"
            or md_file == WIP_FILE
            or "_templates" in md_file.parts
        ):
            continue
        text = md_file.read_text(encoding="utf-8")
        fm = parse_frontmatter(text)
        tags_lower = [t.lower() for t in fm.get("tags", [])]
        if UNFINISHED_TAG not in tags_lower:
            continue

        total += 1
        rel_parent = md_file.parent.relative_to(CONTENT_DIR)
        group_name = str(rel_parent) if str(rel_parent) != "." else "Allgemein"
        stem = md_file.stem
        display = fm.get("title") or stem
        missing = detect_missing(text)
        status = f"Offen: {', '.join(missing)}" if missing else "Bereit zum Abschließen (`unfinished`-Tag entfernen)"
        grouped[group_name].append(f"- [[{stem}|{display}]] — *{status}*")

    lines = [
        "---",
        "title: Entwürfe (Unfinished)",
        "aliases:",
        "  - Entwürfe",
        "  - Unfinished",
        "tags:",
        "  - meta",
        "---",
        "",
        "## Offene Artikel (`#unfinished`)",
        f"> [!todo]+ Aktuell {total} unfertige(r) Artikel",
        "> Diese Seite wird automatisch aktualisiert. Sobald du den Tag `unfinished` aus einem Artikel entfernst, verschwindet er hier automatisch.",
        "",
    ]

    if total == 0:
        lines.append("*Alle Artikel sind fertig! Keine Entwürfe vorhanden.*")
    else:
        for group in sorted(grouped.keys()):
            lines.append(f"### {group}")
            lines.extend(grouped[group])
            lines.append("")

    WIP_FILE.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"Updated {WIP_FILE} ({total} unfinished note(s)).")


if __name__ == "__main__":
    main()