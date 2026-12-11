# German Study Wiki

A personal German language knowledge base built with **Obsidian** and **Quartz 5**, featuring automated cross-device Git synchronization and continuous deployment to GitHub Pages.

**Live Site:** [https://solidarod.github.io/german-wiki/](https://solidarod.github.io/german-wiki/)

## Architecture & Workflow

- **Authoring & Knowledge Graph:** Notes are written in standard Markdown inside **Obsidian**, using wikilinks (`[[...]]`) and frontmatter metadata to connect grammar concepts, verb tables, and vocabulary.
- **Multi-Device Git Sync:**
  - **Linux (Steam Deck):** Automated pull-on-startup and periodic commit-and-push via the Obsidian Git plugin.
  - **Android & iOS/iPadOS:** Native mobile Git clients (**GitSync**) paired with OS-level app lifecycle triggers (Android Application Sync & Apple Shortcuts) to pull on open and push on close.
- **CI/CD Static Publishing:** Pushing changes to the `v5` branch triggers a **GitHub Actions** workflow (`deploy.yml`) that builds the Quartz static site and deploys it directly to **GitHub Pages**.
