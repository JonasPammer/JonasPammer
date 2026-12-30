# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository Overview

Personal GitHub profile repository containing:
- GitHub profile README (README.adoc in AsciiDoc format)
- Personal documentation (JOURNEY.adoc, SETUP.adoc)
- Educational/Blog articles (`./demystifying`)
- Windows PC provisioning scripts (`./provisioner-windows`)
- Hugo + AsciiDoc blog (`./blog`)
- Automated GitHub metrics via GitHub Actions

## Development Commands

### Initial Setup
```bash
# Install pre-commit hooks
pip install -r requirements-dev.txt
pre-commit install

# Validate YAML files
pre-commit run yamllint --all-files
```

### GitHub Actions
```bash
# Manually trigger metrics workflow
gh workflow run metrics.yml

# View workflow status
gh run list --workflow=metrics.yml
```

### Hugo Blog Development
```bash
cd blog

# Start Kroki containers before building (required for diagram generation)
docker-compose up -d

# Start local development server (never with --renderToMemory: diagrams are written to disk)
hugo server --buildDrafts --disableFastRender

# Create a draft with its own folder; pictures go next to index.adoc and are used as image::picture.jpg[]
hugo new content -k posts posts/YYYY-MM-DD-short-title

# Check and build it as it will be published, change nothing
uv run publish.py short-title --dry-run

# Publish it: sets the date, commits only the post, pushes, waits until it is online
uv run publish.py short-title

hugo --gc # Build for production

# Stop Kroki containers (optional after build)
docker-compose down
```

### PowerShell Script Execution
```powershell
# Required before running any provisioning scripts
Set-ExecutionPolicy Bypass -Scope Process -Force

# Bootstrap (initial PC setup from fresh Windows)
Invoke-Expression ((New-Object net.webclient).DownloadString('https://raw.githubusercontent.com/JonasPammer/JonasPammer/master/provisioner-windows/bootstrap.ps1'))

# Main automated setup (run from provisioner-windows directory)
./pc-setup.ps1

# Semi-automated setup (requires user interaction)
./pc-setup-other.ps1

# Repair Windows issues
./pc-repair.ps1
```

## Architecture & Key Concepts

### Document Format
All primary documentation uses **AsciiDoc** (.adoc), not Markdown:
- AsciiDoc syntax: `= Heading`, `== Subheading`, `link:url[text]`
- README.adoc is the main GitHub profile page
- Supports collapsible sections, image embedding, rich formatting
- Cross-references: `@provisioner-windows/README.adoc`

### Windows Provisioner System

**Dependencies & Flow:**
1. All scripts import `utils.ps1` for shared functions (Show-Output, InitializeYAMLConfig, etc.)
2. Configuration cascade: `config.yml` (git-ignored) ← `config.example.yml`
3. Application management via `applications.yml` validated against `applications.schema.json`
4. Scripts create `downloads/` and `logs/` directories for artifacts

**Script Dependencies:**
- `bootstrap.ps1`: Standalone, installs Chocolatey → Git → clones repo
- `pc-setup.ps1`: Requires utils.ps1, config.yml, applications.yml
- `pc-setup-other.ps1`: Requires 1Password CLI (`op`), user interaction for GPG/SSH
- `pc-repair.ps1`: Windows repair utilities, requires admin privileges

**Application Management:**
- `applications.yml`: Custom, Schema-validated, Declarative list using Chocolatey, Winget, or custom installers

### Educational Articles (`./demystifying`)
Self-contained AsciiDoc articles explaining complex topics:
- `conventional_commits.adoc` - Commit message standards
- `linters_and_formatters.adoc` - Code quality tools
- `module_bundlers.adoc` - JavaScript bundling concepts
- `transpilers.adoc` - Language compilation/transformation

### Hugo + AsciiDoc Blog (`./blog`)

**Tech Stack:**
- Hugo Extended (static site generator)
- Asciidoctor (semantic markup with native diagram support)
- GitHub Pages (deployment target)
- GitHub Actions (automated build and deploy)
- Minimalist theme (Git submodule: `blog/themes/PaperMod`)

**Key Features:**
- Client-Side search
- Giscus comments (GitHub Discussions)
- Syntax highlighting (light/dark)
- Copy-to-clipboard buttons on code blocks (hover to reveal)
- Reading time estimates
- Less important: Lightbox (images/videos), Image gallery, YouTube embeds (privacy-friendly), Codepen embeds, Share buttons

**File Structure:**
```
                                        #
blog/
├── config.yml                          # Hugo + AsciiDoc configuration
├── Gemfile                             # Asciidoctor dependencies
├── publish.py                          # Publishes one post; `--check` tests a built site in the workflow
├── archetypes/posts/index.adoc         # Start of a new post
├── content/
│   ├── posts/
│   │   ├── my-text-post.adoc           # Single file (text-only posts)
│   │   └── image-heavy-post/           # Page bundle (with images)
│   │       ├── index.adoc
│   │       ├── image1.jpg
│   │       └── image2.jpg
│   ├── archive.adoc
│   └── search.adoc
├── assets/css/extended/                 # Own styles, bundled by the theme
├── layouts/
│   ├── _partials/                       # Overrides of theme partials: compare them after a theme update
│   └── shortcodes/                      # image-gallery, youtube, codepen
├── static/
│   ├── favicon*, apple-touch-icon.png
│   └── js/copy-to-clipboard.js          # From Asciidoctor Docs UI
└── themes/PaperMod/                     # Git submodule
```

**Hybrid Post Structure:**

Hugo supports two content organization approaches (see [official documentation](https://gohugo.io/content-management/page-bundles/)):

- **Single-file pages**: Create as standalone `.adoc` files (e.g., `posts/2025-01-15-my-thoughts.adoc`)
  - Simple, flat structure with file named after post
  - Best for: Text-only articles, posts using external/remote images
  - Resources must be in `static/` folder

- **Leaf bundles**: Create as directories with `index.adoc` (e.g., `posts/2025-01-15-gallery/index.adoc`)
  - Groups content and resources (images, PDFs) together
  - Best for: Tutorials with screenshots, photo galleries, posts with many local images
  - Resources accessible via Hugo's `.Resources` method for image processing

Reference: https://gohugo.io/content-management/organization/ and https://gohugo.io/content-management/page-bundles/

**Source Verification:**

Never hallucinate code. Always use `git clone` + `cp` commands to fetch real implementations.

All source files include single-line attribution: `{{/* Source: https://... */}}` or `// Source: https://...`

**Code Blocks:**

Features:
- Hover to reveal copy button in top-right corner
- Smart console command extraction (strips `$` prompts, joins with `&&`)
- Language label display (e.g., "BASH | 📋")
- Conditional disable via `role="nocopy"` attribute

**Diagram Support:**

The blog uses Kroki for diagram generation. **Historical Context:**

**Original Problem (Resolved):**
1. `asciidoctor-diagram-plantuml` gem was broken with Java reflection error:
   ```
   Cannot invoke java.lang.reflect.Method.invoke because
   org.asciidoctor.diagram.plantuml.PlantUML.SET_LOCAL_IMAGE_LIMIT is null
   ```
2. Diagrams were generating in the blog root, later in `static/diagrams/`. Hugo copies `static` before it renders
   the pages, so a single build published none of them.

**Solution Implemented:**
- Use Kroki server (Docker containers) for ALL diagram types
- **Gemfile:** `asciidoctor-kroki` (NOT `asciidoctor-diagram` or `asciidoctor-diagram-plantuml`)
- **docker-compose.yml:** 3 services (kroki + mermaid + excalidraw)
- **config.yml:** `asciidoctor-kroki` with `kroki-fetch-diagram`. `imagesdir` and `imagesoutdir` stay unset: diagrams then land in the
  output folder of the page that uses them, and pictures next to a post are found.
- `publish.py` uses https://kroki.io for its test build when no local Kroki runs

**Syntax Highlighting:**
- Asciidoctor uses Rouge for syntax highlighting (`source-highlighter = "rouge"`)
- Theme: `rouge-style: github.dark` (code blocks are dark in both themes)
- Rendering: `rouge-css = "style"` (inline styles, no external CSS needed)
- Inline styles avoids needing to generate and commit rougify's CSS files for specific theme for all

**Deployment:**
- Automatic via GitHub Actions on push to master
- The Hugo version is pinned in the workflow; raise it together with the theme
- The workflow stops before publishing when a page points at a picture, diagram or page that was not built
- The repository is public: a pushed draft can be read on GitHub. Keep drafts uncommitted until `publish.py` publishes them
- Posts carry Jonas's name: publish only after he has seen the rendered page and said yes
- Take a post back: `git revert` its commit and push

### GitHub Actions Workflows

**Metrics Workflow (`.github/workflows/metrics.yml`):**
- Triggers: Daily at midnight UTC, push to master, manual dispatch
- Dependencies: none, it runs on the workflow's own token. WakaTime stays off until the repository secret `WAKATIME_TOKEN` holds an OAuth token (https://wakatime.com/oauth)
- Output: Updates `github-metrics.svg` with auto-commit
- Skip CI: Uses `[skip ci]` in commit message to prevent recursive triggers

## Commit Message Convention

Follow conventional commits:
- `docs:` - Documentation changes
- `chore:` - Maintenance (especially "chore: update metrics [skip ci]")
- `feat:` - New features
- `fix:` - Bug fixes
- `refactor:` - Code restructuring
- Append `[skip ci]` to prevent GitHub Actions runs

**AI-specific requirement:** When making commits, ALWAYS include "(ai)" after the type prefix to identify AI-generated commits.

## Pre-commit Hooks

Configured checks:
- **File conflicts:** check-case-conflict, check-symlinks
- **Line endings:** mixed-line-ending, trailing-whitespace
- **Security:** detect-secrets (excludes .cruft.json)
- **YAML validation:** yamllint with custom config (.yamllint)

Run manually: `pre-commit run --all-files`