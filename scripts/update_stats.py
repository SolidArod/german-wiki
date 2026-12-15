from collections import Counter
from pathlib import Path

CONTENT_DIR = Path("content")
GLOSSARY_DIR = CONTENT_DIR / "Glossary"
INDEX_FILE = CONTENT_DIR / "index.md"

TYPE_LABELS = {
    "nouns": "Nomen (Nouns)",
    "verb": "Verben (Verbs)",
    "adjectives": "Adjektive (Adjectives)",
    "question-words": "Fragewörter (Question Words)",
    "prepositions": "Präpositionen (Prepositions)",
}


def parse_frontmatter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}
    data = {"tags": [], "gender": "", "case": ""}
    in_tags = False
    for line in parts[1].splitlines():
        stripped = line.strip()
        if stripped.startswith("tags:"):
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
        elif stripped.startswith("gender:"):
            in_tags = False
            data["gender"] = stripped.split(":", 1)[1].strip().strip('"').strip("'")
        elif stripped.startswith("case:"):
            in_tags = False
            data["case"] = stripped.split(":", 1)[1].strip().strip('"').strip("'")
        elif stripped and not stripped.startswith("#"):
            in_tags = False
    return data


def main():
    total_vocab = 0
    cefr_counts = Counter()
    type_counts = Counter()
    gender_counts = Counter()

    for md_file in GLOSSARY_DIR.rglob("*.md"):
        if md_file.name.lower() == "index.md":
            continue
        fm = parse_frontmatter(md_file.read_text(encoding="utf-8"))
        tags_lower = [t.lower() for t in fm["tags"]]
        if "unfinished" in tags_lower:
            continue
        total_vocab += 1

        fm = parse_frontmatter(md_file.read_text(encoding="utf-8"))
        tags_lower = [t.lower() for t in fm["tags"]]

        for level in ("a1", "a2", "b1", "b2", "c1", "c2"):
            if level in tags_lower:
                cefr_counts[level.upper()] += 1

        matched_type = False
        for tag_key, label in TYPE_LABELS.items():
            if tag_key in tags_lower:
                type_counts[label] += 1
                matched_type = True
        if not matched_type:
            folder = md_file.parent.name
            type_counts[folder] += 1

        if "nouns" in tags_lower and fm["gender"] in ("der", "die", "das"):
            gender_counts[fm["gender"]] += 1

        concept_count = sum(
        1
        for f in (CONTENT_DIR / "Concepts").rglob("*.md")
        if f.name.lower() != "index.md"
        and "unfinished" not in [t.lower() for t in parse_frontmatter(f.read_text(encoding="utf-8"))["tags"]]
    )


    cefr_str = (
        " • ".join(f"**{lvl}:** {cnt}" for lvl, cnt in sorted(cefr_counts.items()))
        or "Noch keine Einträge"
    )
    type_str = (
        " • ".join(f"**{lbl}:** {cnt}" for lbl, cnt in type_counts.most_common())
        or "Noch keine Einträge"
    )
    total_nouns = sum(gender_counts.values())
    if total_nouns > 0:
        gender_parts = []
        for g in ("der", "die", "das"):
            c = gender_counts[g]
            pct = round((c / total_nouns) * 100)
            gender_parts.append(f"**{g}:** {c} ({pct}%)")
        gender_str = " • ".join(gender_parts)
    else:
        gender_str = "Noch keine Nomen"

    stats_block = (
        "## Wiki-Statistik\n"
        "> [!info]+ Aktueller Lernstand (Automatisch aktualisiert)\n"
        f"> - **Wortschatz gesamt:** {total_vocab} Einträge • **Grammatik & Konzepte:** {concept_count} Artikel\n"
        f"> - **Nach Niveau (GER):** {cefr_str}\n"
        f"> - **Nach Wortart:** {type_str}\n"
        f"> - **Genus-Verteilung (Nomen):** {gender_str}\n"
    )

    if not INDEX_FILE.exists():
        print("content/index.md not found; skipping stats update.")
        return

    index_text = INDEX_FILE.read_text(encoding="utf-8")
    lines = index_text.splitlines()
    new_lines = []
    skip = False
    replaced = False

    for line in lines:
        if line.strip() == "## Wiki-Statistik":
            skip = True
            replaced = True
            new_lines.extend(stats_block.rstrip().splitlines())
            continue
        if skip:
            if line.startswith("## "):
                skip = False
                new_lines.append("")
                new_lines.append(line)
            continue
        new_lines.append(line)

    if not replaced:
        if new_lines and new_lines[-1].strip() != "":
            new_lines.append("")
        new_lines.extend(stats_block.rstrip().splitlines())

    updated_text = "\n".join(new_lines).rstrip() + "\n"
    if updated_text != index_text:
        INDEX_FILE.write_text(updated_text, encoding="utf-8")
        print("Updated ## Wiki-Statistik in content/index.md")
    else:
        print("content/index.md stats already up to date.")


if __name__ == "__main__":
    main()
