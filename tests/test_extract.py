import contextlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from docx import Document as Word
from openpyxl import Workbook
from pypdf import PdfWriter
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw, ImageFont
from tildocs import extract, ExtractionError
from tildocs.cli import main

class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def test_word_block_order_and_unicode(self):
        path = self.root / "sample.docx"
        doc = Word()
        doc.add_paragraph("Қазақша мәтін")
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Күні"
        table.cell(0, 1).text = "Дата"
        doc.add_paragraph("Русский текст")
        doc.save(path)
        result = extract(path)
        self.assertEqual([s.label for s in result.sections], ["paragraph", "table", "paragraph"])
        self.assertEqual(result.sections[1].text, "Күні\tДата")
        self.assertIn("Қазақша", result.to_json())

    def test_excel_unicode_formula_and_sheets(self):
        path = self.root / "sample.xlsx"
        wb = Workbook()
        sheet = wb.active
        sheet.title = "Есеп"
        sheet.append(["Атауы", "Сумма"])
        sheet.append(["Тест", "=1+2"])
        wb.create_sheet("Итоги").append([3])
        wb.save(path)
        result = extract(path)
        self.assertEqual([s.label for s in result.sections], ["Есеп", "Итоги"])
        self.assertIn("=1+2", result.text)
        self.assertNotIn("=1+2", extract(path, formulas=False).text)

    def test_pdf_text_and_blank_page(self):
        path = self.root / "sample.pdf"
        c = canvas.Canvas(str(path))
        c.drawString(100, 700, "Local sample")
        c.showPage()
        c.showPage()
        c.save()
        result = extract(path)
        self.assertIn("Local sample", result.sections[0].text)
        self.assertEqual(len(result.sections), 2)
        self.assertIn("Page 2", result.warnings[0])

    def test_pdf_auto_page_dispatch(self):
        path = self.root / "mixed.pdf"
        c = canvas.Canvas(str(path))
        c.drawString(100, 700, "Text page")
        c.showPage()
        c.showPage()
        c.save()
        with patch("tildocs.core._ocr", return_value="OCR page") as mocked:
            result = extract(path, ocr="auto")
        self.assertEqual([s.method for s in result.sections], ["text", "ocr"])
        self.assertEqual(result.sections[1].text, "OCR page")
        mocked.assert_called_once()

    def test_encrypted_pdf(self):
        p = self.root / "encrypted.pdf"
        w = PdfWriter()
        w.add_blank_page(width=100, height=100)
        w.encrypt("test")
        w.write(p)
        with self.assertRaisesRegex(ExtractionError, "Encrypted"):
            extract(p)

    def test_text_and_cli(self):
        p = self.root / "sample.txt"
        p.write_text("Сәлем, мир!", encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(main([str(p), "--format", "json"]), 0)
        self.assertEqual(json.loads(buf.getvalue())["sections"][0]["text"], "Сәлем, мир!")

    def test_cli_no_overwrite(self):
        p = self.root / "sample.txt"
        p.write_text("original", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(p), "-o", str(p)]), 1)
        self.assertEqual(p.read_text(), "original")

    def test_corrupt_and_unknown(self):
        for filename in ("broken.docx", "unknown.exe"):
            p = self.root / filename
            p.write_text("bad", encoding="utf-8")
            with self.assertRaises(ExtractionError):
                extract(p)

    def test_archive_limit(self):
        p = self.root / "oversized.docx"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("fake", "test" * 100)
        with patch("tildocs.core.MAX_ARCHIVE", 100):
            with self.assertRaisesRegex(ExtractionError, "safety limits"):
                extract(p)

    def test_input_limit(self):
        p = self.root / "sample.txt"
        p.write_text("12345")
        with patch("tildocs.core.MAX_INPUT", 4):
            with self.assertRaisesRegex(ExtractionError, "50 MiB"):
                extract(p)

    def test_image_requires_opt_in(self):
        p = self.root / "sample.png"
        Image.new("RGB", (20, 20)).save(p)
        with self.assertRaisesRegex(ExtractionError, "require"):
            extract(p)

    @unittest.skipUnless(shutil.which("tesseract"), "Tesseract unavailable")
    def test_actual_image_ocr(self):
        p = self.root / "ocr.png"
        img = Image.new("RGB", (900, 200), "white")
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", 64)
        except OSError:
            self.skipTest("DejaVuSans font unavailable")
        ImageDraw.Draw(img).text((40, 40), "LOCAL DOCUMENT", font=font, fill="black")
        img.save(p)
        result = extract(p, ocr="auto", language="eng")
        self.assertIn("LOCAL DOCUMENT", result.text.upper())

if __name__ == "__main__":
    unittest.main()
