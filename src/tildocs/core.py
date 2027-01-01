"""Extract text in document order. No network services are used."""
from dataclasses import dataclass, asdict
from pathlib import Path
import csv
import io
import json
import math
import re
import shutil
import subprocess
import zipfile

MAX_INPUT = 50 * 1024 * 1024
MAX_ARCHIVE = 200 * 1024 * 1024
MAX_CELLS = 500_000
MAX_PIXELS = 30_000_000
MAX_PAGES = 300

class ExtractionError(Exception):
    """An input or dependency prevented extraction."""

@dataclass
class Section:
    label: str
    text: str
    method: str = "text"

@dataclass
class Document:
    format: str
    sections: list[Section]
    warnings: list[str]

    @property
    def text(self) -> str:
        return "\n\n".join(s.text for s in self.sections)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=2)

def _check_zip(path: Path) -> None:
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        if len(entries) > 20_000 or sum(e.file_size for e in entries) > MAX_ARCHIVE:
            raise ExtractionError("Expanded Office archive exceeds safety limits.")

def _table(rows) -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter="\t", lineterminator="\n")
    for row in rows:
        writer.writerow(["" if value is None else str(value) for value in row])
    return output.getvalue().rstrip("\n")

def _docx(path: Path) -> list[Section]:
    from docx import Document as open_doc
    from docx.text.paragraph import Paragraph
    from docx.table import Table
    _check_zip(path)
    doc = open_doc(path)
    results = []
    for block in doc.iter_inner_content():
        if isinstance(block, Paragraph):
            if block.text.strip():
                results.append(Section("paragraph", block.text))
        elif isinstance(block, Table):
            results.append(Section("table", _table([[c.text for c in row.cells] for row in block.rows])))
    return results

def _xlsx(path: Path, formulas: bool) -> list[Section]:
    from openpyxl import load_workbook
    _check_zip(path)
    wb = load_workbook(path, read_only=True, data_only=not formulas, keep_links=False)
    out, count = [], 0
    try:
        for sheet in wb.worksheets:
            if (sheet.max_row or 0) * (sheet.max_column or 0) > MAX_CELLS:
                raise ExtractionError(f"Sheet {sheet.title!r} exceeds the cell limit.")
            def rows():
                nonlocal count
                for row in sheet.iter_rows(values_only=True):
                    count += len(row)
                    if count > MAX_CELLS:
                        raise ExtractionError("Workbook exceeds the cell limit.")
                    yield row
            out.append(Section(sheet.title, _table(rows())))
        return out
    finally:
        wb.close()

def list_ocr_languages() -> list[str]:
    """Return installed Tesseract language codes without processing a document."""
    binary = shutil.which("tesseract")
    if not binary:
        raise ExtractionError("Install Tesseract and the requested language packs.")
    try:
        result = subprocess.run([binary, "--list-langs"], capture_output=True,
                                timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ExtractionError("Could not query installed Tesseract languages.") from exc
    if result.returncode:
        raise ExtractionError("Could not list Tesseract languages. Check the tessdata directory.")
    lines = result.stdout.decode("utf-8", errors="replace").splitlines()
    return sorted({line.strip() for line in lines
                   if re.fullmatch(r"[a-zA-Z0-9_]+", line.strip())})


def _ocr(image, language: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9_]+(?:\+[a-zA-Z0-9_]+)*", language):
        raise ExtractionError("Invalid OCR language, use codes such as kaz+rus+eng.")
    if image.width * image.height > MAX_PIXELS:
        raise ExtractionError("Image exceeds the OCR pixel limit.")
    missing = sorted(set(language.split("+")) - set(list_ocr_languages()))
    if missing:
        raise ExtractionError("Missing Tesseract language packs: " + ", ".join(missing)
                              + ". Run tildocs --list-languages.")
    from PIL import Image, ImageOps
    # Phone photos can be stored sideways; transparent backgrounds should be white.
    oriented = ImageOps.exif_transpose(image)
    if "A" in oriented.getbands() or "transparency" in oriented.info:
        rgba = oriented.convert("RGBA")
        rgb = Image.new("RGB", rgba.size, "white")
        rgb.paste(rgba, mask=rgba.getchannel("A"))
    else:
        rgb = oriented.convert("RGB")
    buf = io.BytesIO()
    rgb.save(buf, format="PNG")
    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", language],
            input=buf.getvalue(), capture_output=True, timeout=90, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ExtractionError("OCR timed out.") from exc
    if result.returncode:
        raise ExtractionError("Tesseract failed. Check installed language packs: " +
                              result.stderr.decode("utf-8", errors="replace")[:1000])
    return result.stdout.decode("utf-8", errors="replace").strip()

def _image(path: Path, language: str) -> list[Section]:
    from PIL import Image
    with Image.open(path) as img:
        # Multi-page TIFF is a common scanner output. Other formats keep their
        # historical first-frame behavior (animated images are not documents).
        count = img.n_frames if img.format == "TIFF" else 1
        if count > MAX_PAGES:
            raise ExtractionError("TIFF exceeds the page limit.")
        sections = []
        for i in range(count):
            img.seek(i)
            if img.width * img.height > MAX_PIXELS:
                raise ExtractionError("Image exceeds the OCR pixel limit.")
            sections.append(Section("image" if count == 1 else f"page {i+1}",
                                    _ocr(img, language), "ocr"))
        return sections

def _pdf_scale(width: float, height: float) -> float:
    """Aim for 300 DPI without exceeding the rounded bitmap pixel budget."""
    if not (math.isfinite(width) and math.isfinite(height) and width > 0 and height > 0):
        raise ExtractionError("Invalid PDF page dimensions.")
    # PDFium rounds each dimension up, including very narrow pages.
    upper = min(300 / 72, MAX_PIXELS / max(width, height))
    if math.ceil(width * upper) * math.ceil(height * upper) <= MAX_PIXELS:
        return upper
    lower = 0.0
    for _ in range(48):
        mid = (lower + upper) / 2
        if math.ceil(width * mid) * math.ceil(height * mid) <= MAX_PIXELS:
            lower = mid
        else:
            upper = mid
    if lower == 0:
        raise ExtractionError("PDF page cannot be rendered within the pixel limit.")
    return lower


def _pdf(path: Path, ocr: str, language: str) -> tuple[list[Section], list[str]]:
    from pypdf import PdfReader
    out, warnings = [], []
    renderer = None
    try:
        with path.open("rb") as stream:
            reader = PdfReader(stream)
            if reader.is_encrypted:
                raise ExtractionError("Encrypted PDFs are not supported.")
            if len(reader.pages) > MAX_PAGES:
                raise ExtractionError("PDF exceeds the page limit.")
            for i, page in enumerate(reader.pages):
                text = "" if ocr == "always" else (page.extract_text() or "").strip()
                method = "text"
                if ocr == "always" or (ocr == "auto" and not text):
                    import pypdfium2 as pdfium
                    if renderer is None:
                        renderer = pdfium.PdfDocument(str(path))
                    rendered_page = renderer[i]
                    try:
                        width, height = rendered_page.get_size()
                        scale = _pdf_scale(width, height)
                        bitmap = rendered_page.render(scale=scale)
                        try:
                            text = _ocr(bitmap.to_pil(), language)
                        finally:
                            bitmap.close()
                    finally:
                        rendered_page.close()
                    method = "ocr"
                if not text:
                    warnings.append(f"Page {i+1}: no text extracted.")
                out.append(Section(f"page {i+1}", text, method))
        return out, warnings
    finally:
        if renderer is not None:
            renderer.close()

def extract(file: str | Path, *, ocr: str = "off",
            language: str = "kaz+rus+eng", formulas: bool = True) -> Document:
    """Read one local file, retaining page, sheet or block boundaries.

    OCR is off by default. For scans use auto or always and install tildocs[ocr].
    """
    path = Path(file)
    if ocr not in {"off", "auto", "always"}:
        raise ExtractionError("OCR mode must be off, auto or always.")
    ext = path.suffix.lower().lstrip(".")
    try:
        if not path.is_file() or path.stat().st_size > MAX_INPUT:
            raise ExtractionError("Input is missing or exceeds the 50 MiB limit.")
        warnings = []
        if ext == "docx":
            sections = _docx(path)
        elif ext == "xlsx":
            sections = _xlsx(path, formulas)
        elif ext == "pdf":
            sections, warnings = _pdf(path, ocr, language)
        elif ext in {"png", "jpg", "jpeg", "webp", "tif", "tiff"}:
            if ocr == "off":
                raise ExtractionError("Images require --ocr auto or --ocr always.")
            sections = _image(path, language)
            warnings.extend(f"{section.label.capitalize()}: no text extracted."
                            for section in sections if not section.text)
        elif ext in {"txt", "md", "csv", "tsv"}:
            sections = [Section("text", path.read_text(encoding="utf-8-sig"))]
        else:
            raise ExtractionError(f"Unsupported format: {ext or '(none)'}")
        if not any(s.text.strip() for s in sections):
            warnings.append("No non-empty text extracted.")
        return Document(ext, sections, warnings)
    except ExtractionError:
        raise
    except ImportError as exc:
        raise ExtractionError("Missing dependency. Install tildocs or tildocs[ocr].") from exc
    except Exception as exc:
        raise ExtractionError(f"Cannot read {ext or 'input'}: {type(exc).__name__}: {exc}") from exc
