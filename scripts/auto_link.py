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
    """Build {lowercase_term: (slug, canonical_display)} sorted longest-first."""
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
                # Strip German definite article prefix (e.g. "der Hund" -> also match "Hund")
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

    # Sort longest terms first so multi-word phrases match before single words
    return sorted(terms.items(), key=lambda item: len(item[0]), reverse=True)

def link_line(line: str, current_slug: str, sorted_terms, linked_slugs: set) -> str:
    """Safely replace first unlinked occurrence per slug on a single prose line."""
    # Skip headings, navigation bars, horizontal rules, and blank lines
    stripped = line.strip()
    if (
        not stripped
        or stripped.startswith("#")
        or stripped.startswith("**Schnellnavigation:**")
        or stripped == "---"
    ):
        return line

    # Split line into protected segments (wikilinks, markdown links, inline code, HTML tags) and plain text
    token_pattern = re.compile(r"(\[\[.*?\]\]|\[.*?\]\(.*?\)|`[^`]+`|<[^>]+>)")
    parts = token_pattern.split(line)

    for i in range(0, len(parts), 2):
        segment = parts[i]
        if not segment.strip():
            continue
        for term_lower, (slug, _) in sorted_terms:
            if slug.lower() == current_slug.lower() or slug in linked_slugs:
                continue
            # Match whole word; case-sensitive for capitalized German nouns, case-insensitive for lowercase words
            flags = 0 if term_lower[0].isupper() else re.IGNORECASE
            word_re = re.compile(rf"(?<![\wÄÖÜäöüß])({re.escape(term_lower)})(?![\wÄÖÜäöüß])", flags)
            if word_re.search(segment):
                is_table_row = stripped.startswith("|")
                def _fmt(m, s=slug, tbl=is_table_row):
                    matched = m.group(1)
                    if matched == s:
                        return f"[[{s}]]"
                    sep = r"\|" if tbl else "|"
                    return f"[[{s}{sep}{matched}]]"
                segment = word_re.sub(_fmt, segment, count=1)
                linked_slugs.add(slug)
        parts[i] = segment

    return "".join(parts)

def process_note(md_path: Path, sorted_terms):
    text = md_path.read_text(encoding="utf-8")
    _, _, fm_raw, body = parse_frontmatter(text)
    current_slug = md_path.stem

    # Track slugs already linked anywhere in the note so we never duplicate links
    existing_links = re.findall(r"\[\[([^|\]]+)", body)
    linked_slugs = {lnk.split("#")[0].strip() for lnk in existing_links}

    out_lines = []
    in_related_section = False
    for line in body.splitlines():
        if line.strip().startswith("## Verwandte Themen"):
            in_related_section = True
            out_lines.append(line)
            continue
        if in_related_section and line.strip().startswith("## "):
            in_related_section = False

        if in_related_section:
            out_lines.append(line)
        else:
            out_lines.append(link_line(line, current_slug, sorted_terms, linked_slugs))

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