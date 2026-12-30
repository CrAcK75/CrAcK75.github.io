"""Write the pages of ``repo`` and ``repo_dev`` from the template in ``addon``.

Kodi reads the two index pages to find the zip of the repository addon, so each page must offer that of its channel. Name
and version of the zip come from the ``addons.xml`` of the last commit, not from the disk: the preview works even when a
sparse checkout leaves ``repo`` and ``repo_dev`` out of the working copy.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
ADDON_DIR = "addon"
TEMPLATE = "index.template"
PREVIEW_DIR = "preview"
# Folder of each channel -> id of the repository addon it offers
CHANNELS = {"repo": "repository.crack75", "repo_dev": "repository.crack75.dev"}
# Addon whose presence in a channel chooses the parts "published" or "unpublished"
ADDON_ID = "plugin.video.xplayer"
# Old address of a page -> address that takes its place, seen from the folder of the old one
MOVED_PAGES = {"repo/xplayer.html": "../addon/xplayer.html"}
PLACEHOLDER = re.compile(r"@([A-Z_]+)@")
# Part of the template kept only when its condition is true
PAGE_PART = re.compile(r"[ \t]*<!-- only (\w+) -->\n(.*?)[ \t]*<!-- end \1 -->\n", re.DOTALL)


class RenderError(Exception):
    """A problem that stops the script before it writes any page."""


def run_git(root: Path, *arguments: str) -> str:
    """Run a git command in the site folder and return its output."""
    try:
        result = subprocess.run(["git", *arguments], cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", check=False)
    except OSError as error:
        raise RenderError(f"Cannot run git: {error}") from error
    if result.returncode != 0:
        raise RenderError(f"git {arguments[0]} failed: {result.stderr.strip()}")
    return result.stdout


def render(root: Path, template: str, channel: str) -> str:
    """Return the index of a channel, with the data of its committed ``addons.xml``."""
    try:
        addons = {addon.attrib["id"]: addon.attrib for addon in ElementTree.fromstring(run_git(root, "show", f"HEAD:{channel}/addons.xml"))}
    except (ElementTree.ParseError, KeyError) as error:
        raise RenderError(f"{channel}/addons.xml cannot be read: {error}") from error
    repository = addons.get(CHANNELS[channel])
    if repository is None or not {"name", "version"} <= repository.keys():
        raise RenderError(f"{channel}/addons.xml does not have {CHANNELS[channel]} with its name and version")
    zip_name = f"{CHANNELS[channel]}-{repository['version']}.zip"
    if not run_git(root, "ls-tree", "HEAD", f"{channel}/{zip_name}"):
        raise RenderError(f"{channel}/{zip_name} is not committed")

    unknown = sorted({part[1] for part in PAGE_PART.finditer(template)} - {*CHANNELS, "published", "unpublished"})
    if unknown:
        raise RenderError(f"Unknown conditions: {', '.join(unknown)}")
    conditions = {channel, "published" if ADDON_ID in addons else "unpublished"}
    page = PAGE_PART.sub(lambda part: part[2] if part[1] in conditions else "", template)
    if "<!-- only " in page or "<!-- end " in page:
        raise RenderError('A part of the template has only one of the comments "only" and "end"')
    values = {"CHANNEL": channel, "REPOSITORY_NAME": repository["name"], "REPOSITORY_ZIP": zip_name}
    used = set(PLACEHOLDER.findall(page))
    unknown = sorted(used - values.keys())
    if unknown:
        raise RenderError(f"Unknown placeholders: {', '.join(unknown)}")
    if "REPOSITORY_ZIP" not in used:
        raise RenderError("The template does not use @REPOSITORY_ZIP@: Kodi would not find the zip")
    return PLACEHOLDER.sub(lambda match: values[match.group(1)], page)


def render_redirect(address: str) -> str:
    """Return a page that leads to another one."""
    return f"""<!DOCTYPE html>
<html lang="it">
<head>
  <meta charset="utf-8">
  <meta http-equiv="refresh" content="0; url={address}">
  <title>Pagina spostata</title>
</head>
<body>
  <p>La pagina è stata spostata: <a href="{address}">apri il nuovo indirizzo</a>.</p>
</body>
</html>
"""


def render_pages(root: Path) -> Dict[str, str]:
    """Render every page by its path in the site, without writing anything."""
    template = (root / ADDON_DIR / TEMPLATE).read_text(encoding="utf-8")
    pages = {f"{channel}/index.html": render(root, template, channel) for channel in CHANNELS}
    pages.update({page: render_redirect(address) for page, address in MOVED_PAGES.items()})
    return pages


def write_pages(folder: Path, pages: Dict[str, str]) -> None:
    """Write the pages under the given folder; the folders of the channels must exist."""
    missing = [channel for channel in CHANNELS if not (folder / channel).is_dir()]
    if missing:
        raise RenderError(f"Missing folders: {', '.join(missing)}. With a sparse checkout use --preview")
    for name, page in pages.items():
        (folder / name).write_bytes(page.encode("utf-8"))
        print(f"Written {folder / name}")


def write_preview(root: Path, pages: Dict[str, str]) -> None:
    """Create again the preview folder with the pages and the presentations they link; the zips are not copied."""
    preview = root / PREVIEW_DIR
    if preview.exists():
        shutil.rmtree(str(preview))
    shutil.copytree(str(root / ADDON_DIR), str(preview / ADDON_DIR))
    for channel in CHANNELS:
        (preview / channel).mkdir()
    write_pages(preview, pages)


def main(arguments: Optional[List[str]] = None, root: Path = ROOT) -> int:
    """Run the command line and return its exit code."""
    parser = argparse.ArgumentParser(description="Write the pages of repo and repo_dev from addon/index.template.")
    parser.add_argument("--preview", action="store_true", help=f"write the pages in {PREVIEW_DIR}/, ignored by git, instead of the site folders")
    options = parser.parse_args(arguments)
    try:
        pages = render_pages(root)
        (write_preview if options.preview else write_pages)(root, pages)
    except (OSError, RenderError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
