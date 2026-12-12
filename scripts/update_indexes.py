import os
import re
from pathlib import Path

CONTENT_DIR = Path("content")
IGNORE_DIRS = {"_templates", ".obsidian", ".git", "private", "templates"}

def get_note_title(md_path: Path) -> str:
    """Extract YAML frontmatter 'title' if present, otherwise fallback to filename."""
    try:
        text = md_path.read_text(encoding="utf-8")
        match = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
        if match:
            for line in match.group(1).splitlines():
                if line.strip().startswith("title:"):
                    title = line.split(":", 1)[1].strip().strip('"').strip("'")
                    if title:
                        return title
    except Exception:
        pass
    return md_path.stem.replace("-", " ")

def update_folder_index(folder: Path):
    index_file = folder / "index.md"
    if not index_file.exists():
        return

    # Find all .md notes in this folder (excluding index.md)
    notes = sorted(
        [p for p in folder.glob("*.md") if p.name.lower() != "index.md"],
        key=lambda p: get_note_title(p).lower()
    )

    content = index_file.read_text(encoding="utf-8")

    # Build the ## Entries block (or remove it if the folder only contains subfolders)
    if notes:
        lines = ["## Entries"]
        for note in notes:
            slug = note.stem
            title = get_note_title(note)
            if title.lower() == slug.lower():
                lines.append(f"- [[{slug}]]")
            else:
                lines.append(f"- [[{slug}|{title}]]")
        entries_block = "\n".join(lines) + "\n"
    else:
        entries_block = ""

    # Replace existing ## Entries section (from '## Entries' to EOF or next '## ')
    pattern = re.compile(r"\n?## Entries\n.*?(?=\n## |\Z)", re.DOTALL)
    if pattern.search(content):
        if entries_block:
            new_content = pattern.sub("\n" + entries_block.rstrip(), content).rstrip() + "\n"
        else:
            new_content = pattern.sub("", content).rstrip() + "\n"
    else:
        if entries_block:
            new_content = content.rstrip() + "\n\n" + entries_block
        else:
            new_content = content

    if new_content != content:
        index_file.write_text(new_content, encoding="utf-8")
        print(f"Updated: {index_file}")

def main():
    for root, dirs, _ in os.walk(CONTENT_DIR):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        folder = Path(root)
        # Skip root content/index.md (homepage)
        if folder == CONTENT_DIR:
            continue
        update_folder_index(folder)

if __name__ == "__main__":
    main()