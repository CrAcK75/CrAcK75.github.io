"""Tests of the site: the pages written by tools/render_indexes.py, in a temporary git repository, and the presentations."""

import contextlib
import io
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SITE / "tools"))

import render_indexes  # noqa: E402

OLD_PAGE = "old page"
INDEXES = ("repo/index.html", "repo_dev/index.html")
PAGES = (*INDEXES, "repo/xplayer.html")
ZIPS = {"repo": "repository.crack75-1.0.0.zip", "repo_dev": "repository.crack75.dev-1.0.0.zip"}
XPLAYER = '<addon id="plugin.video.xplayer" name="XPlayer" version="1.0.0"/>'
UNPUBLISHED_NOTE = "non ha ancora una versione"


class RenderIndexesTests(unittest.TestCase):
    """Render the real template against invented channels: XPlayer is only in the beta one."""

    def setUp(self):
        """Create a site with the real template, the two channels and old pages."""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.git("init", "--quiet")
        shutil.copytree(str(SITE / "addon"), str(self.root / "addon"))
        for name in PAGES:
            self.write(name, OLD_PAGE)
        self.write_channel("repo", "1.0.0")
        self.write_channel("repo_dev", "1.0.0", XPLAYER)
        self.commit()

    def git(self, *arguments):
        """Run git in the temporary site, without the configuration of the user."""
        identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"]
        subprocess.run(["git", *identity, *arguments], cwd=str(self.root), check=True, stdout=subprocess.DEVNULL)

    def write(self, name, content):
        """Write a text file of the temporary site."""
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def write_channel(self, channel, version, other=""):
        """Write the zip of the repository addon of a channel and its list, which can have another addon."""
        repository = render_indexes.CHANNELS[channel]
        self.write(f"{channel}/{repository}-{version}.zip", "zip")
        self.write(f"{channel}/addons.xml", f'<addons><addon id="{repository}" name="Name of {channel}" version="{version}"/>{other}</addons>')

    def commit(self):
        """Commit every change."""
        self.git("add", "-A")
        self.git("commit", "--quiet", "-m", "Test")

    def run_script(self, *arguments):
        """Run the script on the temporary site and return its exit code and its errors."""
        errors = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
            code = render_indexes.main(list(arguments), self.root)
        return code, errors.getvalue()

    def page(self, name):
        """Read a page of the temporary site."""
        return (self.root / name).read_text(encoding="utf-8")

    def assert_stops(self, message):
        """Check that the script fails with a message and that every page is still the old one."""
        code, errors = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn(message, errors)
        self.assertEqual({self.page(name) for name in PAGES}, {OLD_PAGE})

    def test_kodi_sees_the_zip_and_the_lists_of_the_channel(self):
        """The links with a text equal to their address are the files Kodi must find, each in a table row and never in a comment."""
        self.assertEqual(self.run_script(), (0, ""))
        for channel, zip_name in ZIPS.items():
            with self.subTest(channel):
                page = self.page(f"{channel}/index.html")
                files = [link for link, text in re.findall(r'<a href="([^"]*)"[^>]*>\s*(.*?)\s*</a>', page) if link == text]
                self.assertEqual(files, [zip_name, "addons.xml", "addons.xml.md5"])
                for name in files:
                    self.assertIn(f'<tr><td><a href="{name}">{name}</a></td>', page)
                self.assertNotRegex("".join(re.findall(r"<!--.*?-->", page, re.DOTALL)), r"<a\b")

    def test_each_page_has_only_the_parts_of_its_channel(self):
        """Title, address, name of the repository and notes are those of the channel, with nothing of the template left."""
        self.run_script()
        for channel, other, is_beta in (("repo", "repo_dev", False), ("repo_dev", "repo", True)):
            with self.subTest(channel):
                page = self.page(f"{channel}/index.html")
                self.assertEqual(page.count("<title>"), 1)
                self.assertIn(f"<code>https://crack75.github.io/{channel}/</code>", page)
                self.assertIn(f"Name of {channel}<", page)
                self.assertIn(f'<a href="../{other}/">', page)
                self.assertIn('<a href="../addon/xplayer.html">XPlayer</a>', page)
                self.assertEqual("Passare alle versioni stabili" in page, is_beta)
                self.assertEqual("Qualsiasi repository" in page, is_beta)
                self.assertEqual(UNPUBLISHED_NOTE in page, not is_beta)
                self.assertNotRegex(page, r"@[A-Z_]+@|<!-- (only|end) ")

    def test_the_note_disappears_with_the_first_stable_version(self):
        """The stable page stops saying that XPlayer is missing as soon as its list has it."""
        self.write_channel("repo", "1.0.0", XPLAYER)
        self.commit()
        self.run_script()
        self.assertNotIn(UNPUBLISHED_NOTE, self.page("repo/index.html"))

    def test_the_zip_is_that_of_the_committed_list(self):
        """A new version of the repository addon counts only after its commit."""
        self.write_channel("repo_dev", "1.10.0", XPLAYER)
        self.run_script()
        self.assertIn('href="repository.crack75.dev-1.0.0.zip"', self.page("repo_dev/index.html"))
        self.commit()
        self.run_script()
        self.assertIn('href="repository.crack75.dev-1.10.0.zip"', self.page("repo_dev/index.html"))

    def test_the_old_presentation_leads_to_the_new_one(self):
        """The old address of the presentation leads to a page of the site."""
        self.run_script()
        address = re.search(r"url=([^\"]+)", self.page("repo/xplayer.html")).group(1)
        self.assertEqual((SITE / "repo" / address).resolve(), SITE / "addon" / "xplayer.html")

    def test_a_wrong_channel_stops_before_writing(self):
        """A missing zip, a list without the repository, one that is not XML or no list at all stop the script."""
        (self.root / "repo_dev" / ZIPS["repo_dev"]).unlink()
        self.commit()
        self.assert_stops("repo_dev/repository.crack75.dev-1.0.0.zip is not committed")
        for content, message in (
            ("<addons/>", "does not have repository.crack75.dev"),
            ('<addons><addon id="repository.crack75.dev" version="1.0.0"/></addons>', "with its name and version"),
            ("<addons>", "cannot be read"),
        ):
            with self.subTest(content):
                self.write("repo_dev/addons.xml", content)
                self.commit()
                self.assert_stops(message)
        (self.root / "repo_dev" / "addons.xml").unlink()
        self.commit()
        self.assert_stops("git show failed")

    def test_a_wrong_template_stops_before_writing(self):
        """An unknown placeholder, a template without the zip, a part never closed or no template at all stop the script."""
        template = self.root / "addon" / "index.template"
        for content, message in (
            ("@REPOSITORY_ZIP@ @COLOR@", "Unknown placeholders: COLOR"),
            ("no zip", "does not use @REPOSITORY_ZIP@"),
            ("<!-- only repo -->\n@REPOSITORY_ZIP@\n", "only one of the comments"),
            ("@REPOSITORY_ZIP@\n<!-- only stable -->\n<!-- end stable -->\n", "Unknown conditions: stable"),
            (None, "index.template"),
        ):
            with self.subTest(message):
                if content is None:
                    template.unlink()
                else:
                    template.write_text(content, encoding="utf-8")
                self.assert_stops(message)

    def test_a_sparse_checkout_allows_only_the_preview(self):
        """Without the folders of the channels the preview is complete, made again from scratch, and nothing else is written."""
        self.git("sparse-checkout", "set", "--no-cone", "/*", "!/repo/", "!/repo_dev/")
        self.assertFalse((self.root / "repo").exists())
        self.write("preview/old.html", OLD_PAGE)
        self.assertEqual(self.run_script("--preview"), (0, ""))
        self.assertIn(ZIPS["repo_dev"], self.page("preview/repo_dev/index.html"))
        self.assertTrue((self.root / "preview" / "addon" / "xplayer.html").is_file())
        self.assertFalse((self.root / "preview" / "old.html").exists())
        code, errors = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("use --preview", errors)
        self.assertFalse((self.root / "repo").exists())


class PresentationTests(unittest.TestCase):
    """Read the real presentations."""

    def test_pictures_and_links_exist(self):
        """Every picture and local link of a presentation leads to a file of addon/ or to a channel, and no picture is left over."""
        used = set()
        for page in sorted((SITE / "addon").glob("*.html")):
            for address in re.findall(r'(?:src|href)="([^"]+)"', page.read_text(encoding="utf-8")):
                with self.subTest(page=page.name, address=address):
                    if address.startswith("../"):
                        self.assertIn(address.strip("./"), render_indexes.CHANNELS)
                    elif not address.startswith("https://"):
                        self.assertTrue((SITE / "addon" / address).is_file())
                        used.add(address)
        self.assertEqual(used, {f"images/{path.name}" for path in (SITE / "addon" / "images").iterdir()})


if __name__ == "__main__":
    unittest.main()
