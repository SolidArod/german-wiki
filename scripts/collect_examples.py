import re
from pathlib import Path

CONTENT_DIR = Path("content")
GLOSSARY_DIR = CONTENT_DIR / "Glossary"


def parse_frontmatter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    fm_lines = parts[1].splitlines()
        data = {"title": "", "aliases": [], "tags": []}
    in_list = False
    current_key = ""
    for line in fm_lines:
        stripped = line.strip()
        if stripped.startswith("title:"):
            in_list = False
            val = stripped.split(":", 1)[1].strip().strip('"').strip("'")
            data["title"] = val
        elif stripped.startswith("aliases:"):
            in_list = True
            current_key = "aliases"
        elif stripped.startswith("tags:"):
            in_list = True
            current_key = "tags"
            inline = stripped.split(":", 1)[1].strip()
            if inline.startswith("[") and inline.endswith("]"):
                data["tags"].extend(
                    [t.strip().strip('"').strip("'") for t in inline[1:-1].split(",") if t.strip()]
                )
                in_list = False
        elif in_list and stripped.startswith("-"):
            item = stripped[1:].strip().strip('"').strip("'")
            if item:
                data[current_key].append(item)
        elif stripped and not stripped.startswith("#"):
            in_list = False
    return data


def clean_headword(title: str) -> str:
    return re.sub(r"^(der|die|das)\s+", "", title.strip(), flags=re.IGNORECASE)


def extract_examples(text: str) -> list[str]:
    lines = text.splitlines()
    in_examples = False
    examples = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            in_examples = stripped.startswith("## Beispiele")
            continue
        if in_examples:
            if stripped.startswith("> [!quote]- Beispielsätze aus anderen Artikeln"):
                break
            m = re.match(r"^(?:>\s*)?-\s+(.+)$", stripped)
            if m:
                sentence = m.group(1).strip()
                if sentence and sentence != "**":
                    examples.append(sentence)
    return examples


def collect_all_terms() -> dict[str, dict]:
    terms = {}
    for md_file in GLOSSARY_DIR.rglob("*.md"):
        if md_file.name.lower() == "index.md":
            continue
                text = md_file.read_text(encoding="utf-8")
        fm = parse_frontmatter(text)
        if "unfinished" in [t.lower() for t in fm.get("tags", [])]:
            continue
        stem = md_file.stem
        headword = clean_headword(fm["title"]) if fm["title"] else stem
        forms = {stem, headword}
        for alias in fm["aliases"]:
            forms.add(alias)
        escaped = [re.escape(f) for f in sorted(forms, key=len, reverse=True) if f]
        if not escaped:
            continue
        pattern = re.compile(
            r"(?<![A-Za-zÄÖÜäöüß])(?:\[\[[^\]]*?\|)?("
            + "|".join(escaped)
            + r")(?:\]\])?(?![A-Za-zÄÖÜäöüß])",
            re.IGNORECASE,
        )
        terms[stem] = {
            "path": md_file,
            "stem": stem,
            "pattern": pattern,
            "found": [],
        }
    return terms


def strip_wikilinks(s: str) -> str:
    s = re.sub(r"\[\[[^\]|]+\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    return s


def main():
    terms = collect_all_terms()

    for md_file in sorted(CONTENT_DIR.rglob("*.md")):
        if md_file.name.lower() == "index.md" or "_templates" in md_file.parts:
            continue
                source_stem = md_file.stem
        text = md_file.read_text(encoding="utf-8")
        if "unfinished" in [t.lower() for t in parse_frontmatter(text).get("tags", [])]:
            continue
        examples = extract_examples(text)
        for ex in examples:
            plain = strip_wikilinks(ex)
            for target_stem, info in terms.items():
                if target_stem == source_stem:
                    continue
                if info["pattern"].search(plain):
                    entry = f"{ex} *(aus [[{source_stem}]])*"
                    if entry not in info["found"]:
                        info["found"].append(entry)

    updated_count = 0
    for target_stem, info in terms.items():
        md_file = info["path"]
        text = md_file.read_text(encoding="utf-8")
        lines = text.splitlines()

        cleaned_lines = []
        skip_quote = False
        for line in lines:
            if line.strip().startswith("> [!quote]- Beispielsätze aus anderen Artikeln"):
                skip_quote = True
                continue
            if skip_quote:
                if line.startswith(">") or line.strip() == "":
                    continue
                else:
                    skip_quote = False
            cleaned_lines.append(line)

        if info["found"]:
            new_lines = []
            inserted = False
            in_examples = False
            for line in cleaned_lines:
                if line.strip().startswith("## Beispiele"):
                    in_examples = True
                    new_lines.append(line)
                    continue
                if in_examples and line.strip().startswith("## "):
                    new_lines.append("")
                    new_lines.append("> [!quote]- Beispielsätze aus anderen Artikeln")
                    for item in info["found"]:
                        new_lines.append(f"> - {item}")
                    new_lines.append("")
                    in_examples = False
                    inserted = True
                new_lines.append(line)

            if in_examples and not inserted:
                new_lines.append("")
                new_lines.append("> [!quote]- Beispielsätze aus anderen Artikeln")
                for item in info["found"]:
                    new_lines.append(f"> - {item}")
                new_lines.append("")

            final_text = "\n".join(new_lines).rstrip() + "\n"
        else:
            final_text = "\n".join(cleaned_lines).rstrip() + "\n"

        if final_text != text:
            md_file.write_text(final_text, encoding="utf-8")
            updated_count += 1
            print(f"Updated cross-references in {md_file}")

    print(f"Done. Updated {updated_count} glossary file(s).")


if __name__ == "__main__":
    main()
