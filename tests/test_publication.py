"""Regression tests using isolated source and output trees."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import publish


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def source(self, name, text):
        path = self.root / "content" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path


class NavigationTests(Fixture):
    def test_discovery_and_parents(self):
        path = self.source("technology/techniques/wiping.fr.md", "# Essuyage")
        self.source("ignored.es.md", "# Ignored")
        with patch.object(publish, "ROOT", self.root):
            pages = publish.add_parent_pages(publish.discover_pages())
        self.assertEqual(pages["fr", "technology/techniques/wiping"], path)
        self.assertIsNone(pages["fr", "technology"])
        self.assertIsNone(pages["fr", "."])
        self.assertFalse(any(lang == "es" for lang, slug in pages))

    def test_navigation(self):
        titles = {("fr", "."): "Accueil", ("fr", "technology"): "Technologie",
                  ("fr", "technology/a"): "Zèbre", ("fr", "technology/b"): "A & B"}
        self.assertEqual(publish.default_title("technology", "fr"), "Technologie")
        self.assertEqual(publish.page_url("fr", "."), "/fr/")
        self.assertIn("Accueil", publish.breadcrumbs("fr", "technology/a", titles))
        self.assertEqual(publish.breadcrumbs("fr", ".", titles), "")
        nav = publish.child_navigation("fr", "technology", titles)
        self.assertLess(nav.index("A &amp; B"), nav.index("Zèbre"))

    def test_footer_navigation(self):
        titles = {("en", "."): "Home", ("en", "about-this-material"): "About",
                  ("en", "contact"): "Contact", ("fr", "contact"): "Contact"}
        with patch.object(publish, "FOOTER_PAGES", ("about-this-material", "contact")):
            self.assertEqual(publish.child_navigation("en", ".", titles), "")
            footer = publish.footer_navigation("en", titles)
            self.assertLess(footer.index("About"), footer.index("Contact"))
            self.assertNotIn("about-this-material", publish.footer_navigation("fr", titles))
            self.assertEqual(publish.footer_navigation("es", titles), "")

    def test_download(self):
        self.assertEqual(publish.pdf_download("fr", "app", self.root, "Titre"), "")
        folder = self.root / "fr" / "app"
        folder.mkdir(parents=True)
        (folder / "app.pdf").touch()
        link = publish.pdf_download("fr", "app", self.root, "Titre : essai")
        self.assertIn('href="app.pdf"', link)
        self.assertIn('download="Titre - essai.pdf"', link)
        self.assertIn("Télécharger le PDF", link)
        self.assertEqual(publish.insert_pdf_download("<h1>T</h1><p>B</p>", link),
                         "<h1>T</h1>\n" + link + "\n<p>B</p>")
        self.assertEqual(publish.insert_pdf_download("body", link), link + "\nbody")


@unittest.skipUnless(shutil.which("pandoc"), "Pandoc not installed")
class AssemblyTests(Fixture):
    def test_nested_include_and_override(self):
        self.source("techniques/leaf.en.md", "# Leaf\n\n## Details\n")
        self.source("middle.en.md", "# Middle\n\n{{include:2 techniques/leaf.en.md | New title}}\n")
        root = self.source("README.en.md", "# Root\n\n{{include:3 middle.en.md}}\n")
        doc = publish.assemble(root)
        middle = doc["blocks"][1]["c"][1]
        leaf = middle[1]["c"][1]
        self.assertEqual(middle[0]["c"][0], 3)
        self.assertEqual(leaf[0]["c"][0], 4)
        self.assertEqual(leaf[1]["c"][0], 5)
        self.assertEqual(leaf[0]["c"][2][0]["c"], "New")

    def test_invalid_includes(self):
        for body in ("{{include:1 README.en.md}}", "{{include:7 other.en.md}}",
                     "{{include:6 other.en.md}}"):
            with self.subTest(body=body):
                self.source("other.en.md", "# Other\n\n## Details\n")
                root = self.source("README.en.md", "# Root\n\n" + body + "\n")
                with self.assertRaises(ValueError):
                    publish.assemble(root)

    def test_website(self):
        self.source("README.en.md", "# Home\n")
        self.source("README.fr.md", "# Accueil\n")
        self.source("technology/item.fr.md", "# Élément\n")
        self.source("about-this-material.en.md", "# About this material\n")
        self.source("about-this-material.fr.md", "# À propos de ce contenu\n")
        self.source("applications/item.fr.md", "# Application\n")
        (self.root / "templates").mkdir()
        shutil.copy(publish.ROOT / "templates/page.html", self.root / "templates/page.html")
        (self.root / "static").mkdir()
        output = self.root / "out"
        with patch.object(publish, "ROOT", self.root):
            publish.website(output)
        home = (output / "en/index.html").read_text(encoding="utf-8")
        self.assertLess(home.index('href="/fr/"'), home.index("<h1"))
        tech = (output / "fr/technology/index.html").read_text(encoding="utf-8")
        self.assertIn("Technologie", tech)
        self.assertIn('href="/fr/technology/item/"', tech)
        self.assertNotIn('lang="en"', tech)
        for path in output.rglob('index.html'):
            lang = path.relative_to(output).parts[0]
            html = path.read_text(encoding='utf-8')
            label = 'About this material' if lang == 'en' else 'À propos de ce contenu'
            self.assertIn(f'<footer><a href="/{lang}/about-this-material/">{label}</a></footer>', html)
            self.assertEqual(html.count(f'href="/{lang}/about-this-material/"'), 1)
        about = (output / 'fr/about-this-material/index.html').read_text(encoding='utf-8')
        self.assertIn('href="/en/about-this-material/" lang="en"', about)

    def test_mermaid_included(self):
        self.source("techniques/leaf.en.md",
                    "# Leaf\n\n```mermaid\nflowchart TD\n A --> B\n```\n")
        root = self.source("README.en.md",
                           "# Book\n\n{{include:2 techniques/leaf.en.md}}\n")
        doc = publish.assemble(root)
        self.assertIn("mermaid", publish.render(doc, "markdown"))
        def fake_cli(args, **kwargs):
            Path(args[args.index("-o") + 1]).write_bytes(b"image")
        with patch.object(publish.shutil, "which", return_value="mmdc"), \
             patch.object(publish.subprocess, "run", side_effect=fake_cli):
            html_doc = publish.render_mermaid(doc, self.root / "diagrams",
                                              "html5", root, "en")
            tex_doc = publish.render_mermaid(doc, self.root / "diagrams",
                                             "latex", root, "en")
        html = publish.render(html_doc, "html5")
        self.assertIn("diagrams/mermaid-", html)
        self.assertIn("max-width:100%", html)
        self.assertIn(".svg", html)
        self.assertIn(".png", str(tex_doc))
        self.assertEqual(len(list((self.root / "diagrams").iterdir())), 2)
        self.assertIn("mermaid", publish.render(doc, "markdown"))
        with patch.object(publish.shutil, "which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "requires mmdc"):
                publish.render_mermaid(doc, self.root, "html5", root, "en")
            plain = {"blocks": []}
            self.assertEqual(publish.render_mermaid(plain, self.root, "html5", root, "en"), plain)

    def test_svg_included(self):
        leaf = self.source("techniques/leaf.fr.md", "# Feuille\n\n![Étiquette](figure.svg)\n")
        asset = leaf.parent / "figure.svg"
        asset.write_text('<svg xmlns="http://www.w3.org/2000/svg"><text>Étiquette</text></svg>', encoding="utf-8")
        root = self.source("README.fr.md", "# Livre\n\n{{include:2 techniques/leaf.fr.md}}\n")
        doc = publish.assemble(root)
        directory = self.root / "diagrams"
        with patch.object(publish.shutil, "which", return_value=None):
            html = publish.render(publish.publish_svg(publish.assemble(root), directory, "html5"), "html5")
            self.assertIn("diagrams/svg-", html)
            self.assertIn("max-width:100%", html)
            self.assertEqual(next(directory.iterdir()).read_bytes(), asset.read_bytes())
            with self.assertRaisesRegex(RuntimeError, "rsvg-convert"):
                publish.publish_svg(doc, directory, "latex")
        with patch.object(publish.shutil, "which", return_value="rsvg-convert"):
            tex = publish.publish_svg(doc, directory, "latex")
            self.assertIn(asset.as_posix(), str(tex))
        asset.unlink()
        with self.assertRaisesRegex(ValueError, "missing SVG"):
            publish.assemble(root)

    def test_localized_tex(self):
        for lang, label, continued in (("en", "TECHNIQUE", "continued"),
                                        ("fr", "TECHNIQUE", "suite")):
            with self.subTest(lang=lang):
                self.source(f"techniques/item.{lang}.md", "# Item\n\nText.\n")
                root = self.source(f"README.{lang}.md",
                                   f"# Book\n\n{{{{include:3 techniques/item.{lang}.md}}}}\n")
                output = self.root / f"book.{lang}.tex"
                subprocess.run([__import__("sys").executable, str(publish.ROOT / "publish.py"),
                                "document", str(root), str(output)], check=True)
                tex = output.read_text(encoding="utf-8")
                self.assertNotIn('about-this-material', tex)
                self.assertIn(r"\begin{technologybox}{" + label + "}{Item}{" + continued + "}", tex)


if __name__ == "__main__":
    unittest.main()
