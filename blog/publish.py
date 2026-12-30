#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Publish one blog post: checks it, builds the site, commits only the post, pushes, waits until it is online.

    uv run blog/publish.py <part of the folder name>            publish
    uv run blog/publish.py <part of the folder name> --dry-run  check and build only

Standard library only, because the deploy workflow runs `--check` with the runner's own Python.
"""

import argparse
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

BLOG = Path(__file__).resolve().parent
POSTS = BLOG / "content" / "posts"
SITE = "https://blog.jonaspammer.at/"
ACTIONS = "https://github.com/JonasPammer/JonasPammer/actions/workflows/blog-deploy.yml"


def run(*args: str) -> str:
    result = subprocess.run(args, check=False, cwd=BLOG, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode:
        sys.exit(f"`{' '.join(args)}` failed:\n{result.stdout}{result.stderr}")
    return result.stdout.strip()


class Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        wanted = {"img": "src", "script": "src", "link": "href", "a": "href"}.get(tag)
        self.found += [value for name, value in attrs if name == wanted and value]


def check(public: Path) -> None:
    """Stop when a page points at a file of this site that was not built (picture, diagram, style, page)."""
    pages = list(public.rglob("*.html"))
    if not pages:
        sys.exit(f"No pages in {public}")
    missing = set()
    for page in pages:
        relative = page.relative_to(public).as_posix()
        page_url = SITE + relative.removesuffix("index.html")
        parser = Links()
        parser.feed(page.read_text(encoding="utf-8"))
        for link in parser.found:
            url = urlparse(urljoin(page_url, link))
            if url.netloc != urlparse(SITE).netloc:
                continue
            target = public / unquote(url.path).lstrip("/")
            if not (target.is_file() or (target / "index.html").is_file()):
                missing.add(f"  {relative}: {link}")
    if missing:
        sys.exit("Missing files:\n" + "\n".join(sorted(missing)))
    print(f"{len(pages)} pages checked, nothing missing")


def find_post(name: str) -> Path:
    posts = [*POSTS.glob("*/index.adoc"), *POSTS.glob("*.adoc")]
    names = {post: post.parent.name if post.name == "index.adoc" else post.stem for post in posts}
    hits = [post for post in posts if names[post] == name] or [post for post in posts if name in names[post]]
    if len(hits) != 1:
        listing = "\n".join(f"  {names[post]}" for post in sorted(hits or posts))
        sys.exit(f"{len(hits)} posts match '{name}':\n{listing}")
    return hits[0]


def published(text: str) -> tuple[str, str]:
    """Return the title and the text with `draft: false` and the current time as its date."""
    header = re.match(r"---\r?\n(.*?\n)---\r?\n(.*)", text, re.DOTALL)
    if not header:
        sys.exit("The post has no header between two --- lines")
    front, body = header.groups()
    fields = dict(re.findall(r"^(\w+):[ \t]*(.*?)[ \t]*\r?$", front, re.MULTILINE))
    empty = [key for key in ("title", "date", "description") if not fields.get(key, "").strip("\"'")]
    if empty:
        sys.exit(f"Fill in first: {', '.join(empty)}")
    if fields.get("draft") != "true":
        sys.exit("The post is not a draft (`draft: true`); is it published already?")
    if not body.strip():
        sys.exit("The post has no text")
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    changed = re.sub(r"^draft:[^\r\n]*", "draft: false", front, count=1, flags=re.MULTILINE)
    changed = re.sub(r"^date:[^\r\n]*", f"date: {now}", changed, count=1, flags=re.MULTILINE)
    return fields["title"].strip("\"'"), text.replace(front, changed, 1)


def build(public: Path) -> None:
    config = "config.yml"
    try:
        urllib.request.urlopen("http://localhost:8000/health", timeout=2).close()
    except OSError:
        # No local Kroki. The post goes public right after this, so the public server may draw its diagrams.
        overlay = public.parent / "kroki.yml"
        overlay.write_text(
            "markup: {asciidocExt: {attributes: {kroki-server-url: https://kroki.io}}}\n", encoding="utf-8"
        )
        config += f",{overlay}"
    run("hugo", "--config", config, "--destination", str(public))
    check(public)


def wait_until_online(url: str) -> None:
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        try:
            # Cloudflare answers 403 to Python's own user agent.
            request = urllib.request.Request(f"{url}?{int(time.time())}", headers={"User-Agent": "Mozilla/5.0"})
            urllib.request.urlopen(request, timeout=15).close()
        except OSError:
            time.sleep(15)
        else:
            print(f"Online: {url}")
            return
    sys.exit(f"Pushed, but not online after 10 minutes: {ACTIONS}")


def publish(name: str, dry_run: bool) -> None:
    post = find_post(name)
    published(post.read_bytes().decode("utf-8"))
    if not dry_run:
        if run("git", "branch", "--show-current") != "master":
            sys.exit("Switch to the branch master first")
        run("git", "fetch", "origin", "master")
        if run("git", "rev-list", "origin/master..HEAD"):
            sys.exit(
                "There are commits that were never pushed; they would go out with the post. Push or drop them first"
            )
        run("git", "merge", "--ff-only", "origin/master")
        run("git", "submodule", "update", "--init", "themes/PaperMod")

    before = post.read_bytes()
    title, text = published(before.decode("utf-8"))
    folder = post.parent if post.name == "index.adoc" else post
    built = False
    post.write_bytes(text.encode("utf-8"))
    try:
        with tempfile.TemporaryDirectory() as temp:
            public = Path(temp) / "public"
            build(public)
            page = f"posts/{folder.stem if folder == post else folder.name}/"
            if not (public / page / "index.html").is_file():
                sys.exit(f"Hugo did not build {page}")
        built = True
    finally:
        if dry_run or not built:
            post.write_bytes(before)
    if dry_run:
        print(f"Ready to publish: {title}")
        return
    run("git", "add", "--", str(folder))
    run("git", "commit", "-m", f"feat(blog): publish {title}", "--", str(folder))
    run("git", "push", "origin", "master")
    wait_until_online(SITE + page)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("post", nargs="?", help="part of the post's folder name")
    parser.add_argument("--dry-run", action="store_true", help="check and build, change nothing")
    parser.add_argument("--check", type=Path, metavar="DIR", help="only check a site that is already built")
    args = parser.parse_args()
    if args.check:
        check(args.check)
    elif args.post:
        publish(args.post, args.dry_run)
    else:
        parser.error("name a post")


if __name__ == "__main__":
    main()
