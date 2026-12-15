import re
from pathlib import Path

CONTENT_DIR = Path("content")
GLOSSARY_DIR = CONTENT_DIR / "Glossary"
CONCEPTS_DIR = CONTENT_DIR / "Concepts"


def parse_frontmatter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    data = {"title": "", "aliases": [], "tags": []}
    in_list = False
    current_key = ""
    for line in parts[1].splitlines():
        stripped = line.strip()
        if stripped.startswith("title:"):
            in_list = False
            data["title"] = stripped.split(":", 1)[1].strip().strip('"').strip("'")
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


def is_unfinished(fm: dict) -> bool:
    return "unfinished" in [t.lower() for t in fm.get("tags", [])]


def clean_headword(title: str) -> str:
    return re.sub(r"^(der|die|das)\s+", "", title.strip(), flags=re.IGNORECASE)


def build_link_map() -> list[tuple[str, re.Pattern]]:
    term_to_stem = {}
    for base_dir in (GLOSSARY_DIR, CONCEPTS_DIR):
        if not base_dir.exists():
            continue
        for md_file in base_dir.rglob("*.md"):
            if md_file.name.lower() == "index.md":
                continue
            text = md_file.read_text(encoding="utf-8")
            fm = parse_frontmatter(text)
            if is_unfinished(fm):
                continue

            stem = md_file.stem
            forms = {stem}
            if fm["title"]:
                forms.add(clean_headword(fm["title"]))
            for alias in fm["aliases"]:
                forms.add(alias)

            for form in forms:
                clean_form = form.strip()
                if len(clean_form) >= 2:
                    term_to_stem.setdefault(clean_form, stem)

    # Sort longest terms first so longer phrases/words match before substrings
    compiled = []
    for term in sorted(term_to_stem.keys(), key=len, reverse=True):
        stem = term_to_stem[term]
        pattern = re.compile(
            r"(?<![A-Za-zÄÖÜäöüß0-9_-])(" + re.escape(term) + r")(?![A-Za-zÄÖÜäöüß0-9_-])",
            re.IGNORECASE,
        )
        compiled.append((stem, pattern))
    return compiled


def link_line(line: str, current_stem: str, link_map: list[tuple[str, re.Pattern]]) -> str:
    # Protect existing [[wikilinks]], [markdown](links), and `inline code`
    protected = []

    def stash(match: re.Match) -> str:
        idx = len(protected)
        protected.append(match.group(0))
        return f"\x00PROT{idx}\x00"

    temp = re.sub(r"\[\[[^\]]+\]\]|\[[^\]]+\]\([^)]+\)|`[^`]+`", stash, line)

    for target_stem, pattern in link_map:
        if target_stem.lower() == current_stem.lower():
            continue

        def replace_with_link(m: re.Match) -> str:
            matched_word = m.group(1)
            if matched_word.lower() == target_stem.lower() and matched_word == target_stem:
                replacement = f"[[{target_stem}]]"
            else:
                replacement = f"[[{target_stem}|{matched_word}]]"
            idx = len(protected)
            protected.append(replacement)
            return f"\x00PROT{idx}\x00"

        temp = pattern.sub(replace_with_link, temp)

    for idx, original in enumerate(protected):
        temp = temp.replace(f"\x00PROT{idx}\x00", original)

    return temp


def process_file(md_file: Path, link_map: list[tuple[str, re.Pattern]]) -> bool:
    text = md_file.read_text(encoding="utf-8")
    fm = parse_frontmatter(text)
    if is_unfinished(fm):
        return False

    lines = text.splitlines()
    out_lines = []
    in_frontmatter = False
    fm_delimiters = 0
    in_code_block = False
    skip_section = False
    current_stem = md_file.stem

    for line in lines:
        stripped = line.strip()

        # Track YAML frontmatter at top of file
        if stripped == "---" and fm_delimiters < 2:
            fm_delimiters += 1
            in_frontmatter = fm_delimiters == 1
            out_lines.append(line)
            continue
        if in_frontmatter:
            out_lines.append(line)
            continue

        # Track fenced code blocks
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            out_lines.append(line)
            continue
        if in_code_block:
            out_lines.append(line)
            continue

        # Check section headings
        if stripped.startswith("## "):
            skip_section = (
                stripped.startswith("## Verwandte Themen")
                or stripped.startswith("## Aussprache")
                or stripped.startswith("## Quelle")
                or "(Englisch)" in stripped
            )
            out_lines.append(line)
            continue

        # Never modify headings, navigation bars, or callout header lines
        if (
            skip_section
            or stripped.startswith("#")
            or stripped.startswith("**Schnellnavigation:**")
            or stripped.startswith("> [!")
        ):
            out_lines.append(line)
            continue

        out_lines.append(link_line(line, current_stem, link_map))

    new_text = "\n".join(out_lines).rstrip() + "\n"
    if new_text != text:
        md_file.write_text(new_text, encoding="utf-8")
        return True
    return False


def main():
    link_map = build_link_map()
    updated = 0
    for md_file in sorted(CONTENT_DIR.rglob("*.md")):
        if (
            md_file.name.lower() == "index.md"
            or md_file.name == "Entwuerfe.md"
            or "_templates" in md_file.parts
        ):
            continue
        if process_file(md_file, link_map):
            updated += 1
            print(f"Auto-linked: {md_file}")
    print(f"Done. Updated {updated} file(s).")


if __name__ == "__main__":
    main()
