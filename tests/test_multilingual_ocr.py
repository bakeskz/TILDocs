"""Real Tesseract tests using generated, non-personal document images."""
import contextlib
import io
import math
import os
from pathlib import Path
import re
import tempfile
import unicodedata
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

from tildocs import ExtractionError, extract, list_ocr_languages
from tildocs.cli import main
from tildocs.core import _pdf_scale, MAX_PIXELS

KAZ = "Өтініш 2027 жылғы 15 қаңтарда қабылданды.\nЖұмыстың нәтижесі тексерілді."
RUS = "Служебная записка № 123\nОтпуск с 15 января по 29 января 2027 года.\nДокумент проверен."
MIXED = "Сынақ құжаты 2027\nҚызметкердің өтініші тіркелді.\nДокумент принят 15 января.\nСрок: 14 календарных дней."


def normalize(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def character_error_rate(reference, observed):
    """Levenshtein distance / reference length, ignoring whitespace runs only."""
    a, b = normalize(reference), normalize(observed)
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(prev[j] + 1, current[-1] + 1, prev[j-1] + (x != y)))
        prev = current
    return prev[-1] / max(1, len(a))


class OCRDiagnosticsTests(unittest.TestCase):
    def test_missing_requested_language_cannot_silently_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "sample.png"
            Image.new("RGB", (100, 100), "white").save(path)
            with patch("tildocs.core.list_ocr_languages", return_value=["eng"]):
                with self.assertRaisesRegex(ExtractionError, "Missing Tesseract language packs: kaz, rus"):
                    extract(path, ocr="auto", language="kaz+rus+eng")

    def test_pdf_bitmap_budget_includes_rounding(self):
        for width, height in [(595, 842), (842, 1191), (40000, 80000), (1, 100_000_000)]:
            scale = _pdf_scale(width, height)
            self.assertGreater(scale, 0)
            self.assertLessEqual(math.ceil(width * scale) * math.ceil(height * scale), MAX_PIXELS)
        self.assertAlmostEqual(_pdf_scale(595, 842), 300 / 72)
        with self.assertRaisesRegex(ExtractionError, "Invalid PDF page"):
            _pdf_scale(0, 842)

    def test_cli_lists_languages_without_a_file(self):
        with patch("tildocs.cli.list_ocr_languages", return_value=["eng", "kaz", "rus"]):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["--list-languages"]), 0)
            self.assertEqual(out.getvalue().splitlines(), ["eng", "kaz", "rus"])


class RealMultilingualOCRTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            installed = set(list_ocr_languages())
            if not {"kaz", "rus", "eng"} <= installed:
                raise RuntimeError("Install Tesseract kaz, rus and eng language packs")
            cls.font = ImageFont.truetype("DejaVuSans.ttf", 48)
        except (ExtractionError, RuntimeError, OSError) as exc:
            if os.environ.get("TILDOCS_REQUIRE_MULTILINGUAL_OCR") == "1":
                raise AssertionError(f"Required OCR test prerequisites missing: {exc}") from exc
            raise unittest.SkipTest(str(exc))

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def image(self, text, *, transparent=False):
        mode = "RGBA" if transparent else "RGB"
        background = (0, 0, 0, 0) if transparent else "white"
        image = Image.new(mode, (1600, 460), background)
        ImageDraw.Draw(image).multiline_text((50, 50), text, font=self.font,
                                            fill="black", spacing=18)
        return image

    def assertOCR(self, reference, output, required):
        error = character_error_rate(reference, output)
        self.assertLessEqual(error, 0.05, f"CER {error:.3f}: {output!r}")
        for phrase in required:
            self.assertIn(phrase, output)

    def test_kazakh_png(self):
        path = self.root / "kaz.png"
        self.image(KAZ).save(path)
        result = extract(path, ocr="auto", language="kaz")
        self.assertEqual(result.sections[0].method, "ocr")
        self.assertOCR(KAZ, result.text, ["15 қаңтар", "Жұмыстың нәтижесі"])

    def test_russian_jpeg(self):
        path = self.root / "rus.jpg"
        self.image(RUS).save(path, quality=85)
        result = extract(path, ocr="auto", language="rus")
        self.assertOCR(RUS, result.text, ["№ 123", "15 января", "29 января 2027"])

    def test_mixed_language_transparent_png(self):
        path = self.root / "mixed.png"
        self.image(MIXED, transparent=True).save(path)
        result = extract(path, ocr="auto", language="kaz+rus+eng")
        self.assertOCR(MIXED, result.text, ["Қызметкердің", "14 календарных дней"])

    def test_phone_photo_exif_orientation(self):
        path = self.root / "rotated.jpg"
        rotated = self.image(RUS).transpose(Image.Transpose.ROTATE_90)
        exif = rotated.getexif()
        exif[274] = 6  # clockwise correction to the stored image
        rotated.save(path, exif=exif, quality=90)
        result = extract(path, ocr="auto", language="rus")
        self.assertOCR(RUS, result.text, ["№ 123", "29 января 2027"])

    def test_multipage_tiff_order_and_text(self):
        path = self.root / "scan.tiff"
        self.image(KAZ).save(path, save_all=True, append_images=[self.image(RUS)],
                             compression="tiff_lzw")
        result = extract(path, ocr="auto", language="kaz+rus+eng")
        self.assertEqual([s.label for s in result.sections], ["page 1", "page 2"])
        self.assertEqual([s.method for s in result.sections], ["ocr", "ocr"])
        self.assertOCR(KAZ, result.sections[0].text, ["15 қаңтар"])
        self.assertOCR(RUS, result.sections[1].text, ["29 января 2027"])

    def test_tiff_page_limit(self):
        path = self.root / "scan.tiff"
        self.image(KAZ).save(path, save_all=True, append_images=[self.image(RUS)])
        with patch("tildocs.core.MAX_PAGES", 1):
            with self.assertRaisesRegex(ExtractionError, "TIFF exceeds the page limit"):
                extract(path, ocr="auto", language="kaz+rus+eng")

    def test_mixed_pdf_real_auto_ocr(self):
        path = self.root / "mixed.pdf"
        c = canvas.Canvas(str(path), pagesize=(560, 220))
        c.drawString(25, 180, "TEXT LAYER 2027")
        c.showPage()
        c.drawImage(ImageReader(self.image(MIXED)), 0, 0, width=560, height=161)
        c.showPage()
        c.save()
        result = extract(path, ocr="auto", language="kaz+rus+eng")
        self.assertEqual([s.method for s in result.sections], ["text", "ocr"])
        self.assertIn("TEXT LAYER 2027", result.sections[0].text)
        self.assertOCR(MIXED, result.sections[1].text, ["Қызметкердің", "14 календарных дней"])


if __name__ == "__main__":
    unittest.main()
