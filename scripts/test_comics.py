"""Regression checks for readable strips and safe archive redraws."""

import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import build_comics
from comic_renderer import render_comic

NS = {"s": "http://www.w3.org/2000/svg"}


def render(review, **kwargs):
    return render_comic(
        comic_id=85,
        title="#085 — Test & <film>",
        film="Test & <film>",
        year="2026",
        rating_stars="★★★½",
        review_text=review,
        **kwargs,
    )[0]


class RendererTests(unittest.TestCase):
    def test_older_films_get_relevant_subjects(self):
        cases = [
            ("Gladiator II", "I loved this.", "duel"),
            ("The Karate Kid", "nostalgia and chan goes hard eh", "duel"),
            ("Dune", "I loved the soundtrack.", "desert"),
            ("The Odyssey", "Watched on Sunday.", "voyage"),
            ("Home Alone", "I fickin love this", "traps"),
            ("Home Alone 2: Lost in New York", "I love Joe Pesci.", "traps"),
            ("Rain Man", "Absolutely loved everything. 246 toothpicks.", "numbers"),
            ("TRON: Legacy", "Crazy soundtrack, daft punk!", "grid"),
            ("Spider-Man: Brand New Day", "Watched on Friday.", "web"),
            ("The Grand Budapest Hotel", "Loved the cast.", "hotel"),
            ("Clashing Through the Snow", "bokkalo movie", "winter"),
            ("An Unfamiliar Film", "I love the cast!", "cinema"),
        ]
        for film, review, expected in cases:
            with self.subTest(film=film):
                svg, _ = render_comic(
                    comic_id=1,
                    title=film,
                    film=film,
                    year="",
                    rating_stars="",
                    review_text=review,
                )
                root = ET.fromstring(svg)
                self.assertEqual(
                    root.find('.//s:g[@class="panel"]', NS).get("data-scene"), expected
                )

    def test_comparison_review_gets_its_visual_comparison(self):
        svg, _ = render_comic(
            comic_id=82,
            title="A Beautiful Mind",
            film="A Beautiful Mind",
            year="2001",
            rating_stars="★★",
            review_text="if imitation game and shutter island have a baby together",
        )
        root = ET.fromstring(svg)
        labels = [
            n.text for n in root.findall('.//s:text[@class="annotation"]/s:tspan', NS)
        ]
        self.assertIn("The Imitation Game", labels)
        self.assertIn("Shutter Island", labels)

    def test_film_subject_guides_the_art_even_with_incidental_review_keywords(self):
        svg, _ = render_comic(
            comic_id=1,
            title="F1",
            film="F1",
            year="2025",
            rating_stars="★★★½",
            review_text="I love the soundtrack.",
        )
        root = ET.fromstring(svg)
        self.assertEqual(
            root.find('.//s:g[@class="panel"]', NS).get("data-scene"), "action"
        )

    def test_review_is_printed_once_without_dropped_words(self):
        review = (
            "i came for the soundtrack. stayed for the existential crisis. "
            + "one very long unpunctuated thought about the movie " * 16
        )
        root = ET.fromstring(render(review))
        nodes = root.findall('.//s:text[@class="review"]', NS)
        printed = " ".join(" ".join(node.itertext()) for node in nodes)
        self.assertEqual(" ".join(review.split()), " ".join(printed.split()))

    def test_svg_carries_review_source_for_lossless_redraw(self):
        review = "A rat & a chef <3. café, déjà vu, ★★★★★"
        root = ET.fromstring(render(review))
        source = root.find("s:metadata", NS)
        self.assertIsNotNone(source)
        self.assertEqual(json.loads(source.text)["review_text"], review)

    def test_image_embeds_its_handwritten_font(self):
        root = ET.fromstring(render("what a film."))
        style = root.find(".//s:style", NS).text
        self.assertIn("data:font/woff2;base64,", style)

    def test_redraw_is_deterministic(self):
        self.assertEqual(
            render("A film worth revisiting."), render("A film worth revisiting.")
        )

    def test_mobile_strip_fits_a_phone(self):
        root = ET.fromstring(render("A thought. " * 50, stacked=True))
        self.assertLessEqual(float(root.get("width")), 400)
        printed = " ".join(
            " ".join(n.itertext())
            for n in root.findall('.//s:text[@class="review"]', NS)
        )
        self.assertEqual(printed.split(), ("A thought. " * 50).split())


class ArchiveTests(unittest.TestCase):
    def test_redraw_keeps_ids_links_dates_and_state_without_network(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            comics, images = root / "_comics", root / "assets/comics"
            comics.mkdir()
            images.mkdir(parents=True)
            document = comics / "085-test.md"
            state_file = root / "state.json"
            state_text = '{"by_guid": {"letterboxd-review-85": 85}, "next_id": 86}'
            state_file.write_text(state_text)
            original = (
                '---\nid: 85\ntitle: "#085 — Test"\nfilm: "Test"\nyear: "2026"\n'
                'rating: "★★★★★"\nalt: "original hover"\n'
                'date: "2026-11-28"\nletterboxd_url: "https://letterboxd.com/example/"\n'
                'guid: "letterboxd-review-85"\nsvg: "/assets/comics/085.svg"\n'
                'permalink: "/comics/085/"\n---\n'
            )
            document.write_text(original)
            (images / "085.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg"><text>header</text>'
                "<text><tspan>First sentence.</tspan><tspan>Second sentence.</tspan></text>"
                "<text><tspan>Second sentence.</tspan></text></svg>"
            )
            with (
                patch.object(build_comics, "COMICS_DIR", comics),
                patch.object(build_comics, "SVG_DIR", images),
                patch.object(build_comics, "STATE_FILE", state_file),
                patch.object(
                    build_comics,
                    "fetch_rss",
                    side_effect=AssertionError("redraw must be offline"),
                ),
            ):
                build_comics.redraw_archive()
            self.assertEqual(document.read_text(), original)
            self.assertEqual(state_file.read_text(), state_text)
            svg = ET.parse(images / "085.svg").getroot()
            source = json.loads(svg.find("s:metadata", NS).text)
            self.assertEqual(source["review_text"], "First sentence. Second sentence.")
            self.assertTrue((images / "085-mobile.svg").exists())


if __name__ == "__main__":
    unittest.main()
