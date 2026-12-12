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

def get_folder_title(folder: Path) -> str:
    """Get folder display title from its index.md frontmatter or clean folder name."""
    index_file = folder / "index.md"
    if index_file.exists():
        title = get_note_title(index_file)
        if title.lower() != "index":
            return title
    return folder.name.replace("-", " ")

def ensure_index_exists(folder: Path):
    """Create a clean placeholder index.md if a new subfolder doesn't have one yet."""
    index_file = folder / "index.md"
    if index_file.exists():
        return

    display_title = folder.name.replace("-", " ")
    placeholder = (
        f"---\n"
        f"title: {display_title}\n"
        f"---\n\n"
        f"Overview and study notes for **{display_title}**.\n"
    )
    index_file.write_text(placeholder, encoding="utf-8")
    print(f"Created placeholder index: {index_file}")

def update_folder_index(folder: Path):
    ensure_index_exists(folder)
    index_file = folder / "index.md"
    content = index_file.read_text(encoding="utf-8")

    # 1. Detect immediate subfolders (excluding ignored dirs)
    subfolders = sorted(
        [d for d in folder.iterdir() if d.is_dir() and d.name not in IGNORE_DIRS],
        key=lambda d: get_folder_title(d).lower()
    )

    # Ensure every subfolder has an index.md first so we can read its title
    for sub in subfolders:
        ensure_index_exists(sub)

    if subfolders:
        sub_lines = ["## Subsections"]
        for sub in subfolders:
            sub_title = get_folder_title(sub)
            sub_lines.append(f"- [{sub_title}](./{sub.name}/index.md)")
        subsections_block = "\n".join(sub_lines) + "\n"
    else:
        subsections_block = ""

    # Replace or insert ## Subsections (or ## Categories / ## Collections if already customized)
    has_custom_sub_heading = bool(re.search(r"\n## (Categories|Collections)\n", content))
    if not has_custom_sub_heading:
        sub_pattern = re.compile(r"\n?## Subsections\n.*?(?=\n## |\Z)", re.DOTALL)
        if sub_pattern.search(content):
            if subsections_block:
                content = sub_pattern.sub("\n" + subsections_block.rstrip(), content).rstrip() + "\n"
            else:
                content = sub_pattern.sub("", content).rstrip() + "\n"
        elif subsections_block:
            # Insert ## Subsections before ## Entries if ## Entries exists, otherwise at EOF
            entries_pos = content.find("\n## Entries")
            if entries_pos != -1:
                content = content[:entries_pos].rstrip() + "\n\n" + subsections_block + content[entries_pos:]
            else:
                content = content.rstrip() + "\n\n" + subsections_block

    # 2. Find all .md notes in this folder (excluding index.md)
    notes = sorted(
        [p for p in folder.glob("*.md") if p.name.lower() != "index.md"],
        key=lambda p: get_note_title(p).lower()
    )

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

    # Replace or append ## Entries section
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

    orig_content = index_file.read_text(encoding="utf-8")
    if new_content != orig_content:
        index_file.write_text(new_content, encoding="utf-8")
        print(f"Updated: {index_file}")

def main():
    # Walk bottom-up so newly created child index.md files exist before parent folders scan them
    for root, dirs, _ in os.walk(CONTENT_DIR, topdown=False):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        folder = Path(root)
        if folder == CONTENT_DIR:
            continue
        update_folder_index(folder)

if __name__ == "__main__":
    main()