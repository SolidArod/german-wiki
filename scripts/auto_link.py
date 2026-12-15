import os
import re
from pathlib import Path

CONTENT_DIR = Path("content")
IGNORE_DIRS = {"_templates", ".obsidian", ".git", "private", "templates"}

def parse_frontmatter(text: str):
    """Extract title and optional aliases list from YAML frontmatter."""
    title = None
    aliases = []
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not match:
        return title, aliases, "", text

    fm_raw = match.group(0)
    body = text[len(fm_raw):]
    fm_lines = match.group(1).splitlines()

    in_aliases = False
    for line in fm_lines:
        stripped = line.strip()
        if stripped.startswith("title:"):
            in_aliases = False
            val = stripped.split(":", 1)[1].strip().strip('"').strip("'")
            if val:
                title = val
        elif stripped.startswith("aliases:"):
            in_aliases = True
            rest = stripped.split(":", 1)[1].strip()
            if rest.startswith("[") and rest.endswith("]"):
                aliases.extend([a.strip().strip('"').strip("'") for a in rest[1:-1].split(",") if a.strip()])
                in_aliases = False
        elif in_aliases and stripped.startswith("- "):
            val = stripped[2:].strip().strip('"').strip("'")
            if val:
                aliases.append(val)
        elif not line.startswith(" ") and not line.startswith("\t"):
            in_aliases = False

    return title, aliases, fm_raw, body

def build_term_map():
    """Build [(term_lower, slug)] sorted longest-first."""
    terms = {}
    for root, dirs, _ in os.walk(CONTENT_DIR):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        for fname in os.listdir(root):
            if not fname.endswith(".md") or fname.lower() == "index.md":
                continue
            path = Path(root) / fname
            slug = path.stem
            text = path.read_text(encoding="utf-8")
            title, aliases, _, _ = parse_frontmatter(text)

            candidates = set()
            if title:
                candidates.add(title)
                for art in ("der ", "die ", "das "):
                    if title.lower().startswith(art) and len(title) > len(art) + 1:
                        candidates.add(title[len(art):].strip())
            candidates.add(slug.replace("-", " "))
            for a in aliases:
                candidates.add(a)

            for term in candidates:
                clean = term.strip()
                if len(clean) < 2:
                    continue
                terms[clean.lower()] = (slug, clean)

    return sorted(terms.items(), key=lambda item: len(item[0]), reverse=True)

def link_segment(segment: str, current_slug: str, sorted_terms, is_table_row: bool) -> str:
    """Recursively split around newly created wikilinks so every occurrence is linked safely without nesting."""
    if not segment.strip():
        return segment

    for term_lower, (slug, canonical) in sorted_terms:
        if slug.lower() == current_slug.lower():
            continue
        # Capitalized German nouns stay case-sensitive; lowercase words match any sentence capitalization (e.g. mit / Mit)
        flags = 0 if canonical[0].isupper() else re.IGNORECASE
        word_re = re.compile(rf"(?<![\wÄÖÜäöüß])({re.escape(term_lower)})(?![\wÄÖÜäöüß])", flags)
        match = word_re.search(segment)
        if match:
            matched = match.group(1)
            if matched == slug:
                link_str = f"[[{slug}]]"
            else:
                sep = r"\|" if is_table_row else "|"
                link_str = f"[[{slug}{sep}{matched}]]"

            before = link_segment(segment[:match.start()], current_slug, sorted_terms, is_table_row)
            after = link_segment(segment[match.end():], current_slug, sorted_terms, is_table_row)
            return before + link_str + after

    return segment

def link_line(line: str, current_slug: str, sorted_terms) -> str:
    stripped = line.strip()
    if (
        not stripped
        or stripped.startswith("#")
        or stripped.startswith("**Schnellnavigation:**")
        or stripped == "---"
    ):
        return line

    is_table_row = stripped.startswith("|")
    # Protect existing [[wikilinks]], [md](links), `code`, and <tags>
    token_pattern = re.compile(r"(\[\[.*?\]\]|\[.*?\]\(.*?\)|`[^`]+`|<[^>]+>)")
    parts = token_pattern.split(line)

    for i in range(0, len(parts), 2):
        parts[i] = link_segment(parts[i], current_slug, sorted_terms, is_table_row)

    return "".join(parts)

def process_note(md_path: Path, sorted_terms):
    text = md_path.read_text(encoding="utf-8")
    _, _, fm_raw, body = parse_frontmatter(text)
    current_slug = md_path.stem

    out_lines = []
    skip_section = False
    for line in body.splitlines():
        stripped_h = line.strip()
                if stripped_h.startswith("## "):
            skip_section = (
                stripped_h.startswith("## Verwandte Themen")
                or stripped_h.startswith("## Aussprache")
                or "(Englisch)" or
"## Quelle" in stripped_h
            )
            out_lines.append(line)
            continue

        if skip_section:
            out_lines.append(line)
        else:
            out_lines.append(link_line(line, current_slug, sorted_terms))

    new_text = fm_raw + "\n".join(out_lines)
    if text.endswith("\n") and not new_text.endswith("\n"):
        new_text += "\n"

    if new_text != text:
        md_path.write_text(new_text, encoding="utf-8")
        print(f"Auto-linked: {md_path}")

def main():
    sorted_terms = build_term_map()
    for root, dirs, _ in os.walk(CONTENT_DIR):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        for fname in os.listdir(root):
            if not fname.endswith(".md") or fname.lower() == "index.md":
                continue
            process_note(Path(root) / fname, sorted_terms)

if __name__ == "__main__":
    main()