# TILDocs

[Қазақша](README.kk.md) · [Русский](README.ru.md)

Local document extraction for multilingual workflows. TIL means language in Kazakh.

TILDocs is a small Python toolkit that turns Word, Excel, PDF and scanned images into searchable text and structured JSON. Built for document workflows where Kazakh and Russian frequently appear together. It runs without an account or cloud API.

## Install from source

Python 3.10 or later.

```sh
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install .
# Optional scanned documents / image OCR
python -m pip install ".[ocr]"
```

For OCR, install [Tesseract](https://tesseract-ocr.github.io/) and the language data for Kazakh (`kaz`), Russian (`rus`) and English (`eng`). On Debian/Ubuntu:

```sh
sudo apt install tesseract-ocr tesseract-ocr-kaz tesseract-ocr-rus tesseract-ocr-eng
tildocs --list-languages
```

On Windows, install Tesseract, place its executable on PATH, and ensure the three language data files are installed. No OCR data is bundled.

Version 0.2 adds language verification, corrected photo orientation and transparent backgrounds, higher-quality bounded PDF rendering, and multi-page TIFF extraction. All processing remains local.

## CLI

```sh
tildocs notice.docx
tildocs report.xlsx --format json -o report.json
tildocs scan.pdf --ocr auto --lang kaz+rus+eng -o scan.txt
tildocs photo.jpg --ocr always
tildocs scan.tiff --ocr auto --lang kaz+rus --format json
tildocs --list-languages
```

## Python API

```python
from tildocs import extract

document = extract("notice.docx")
print(document.text)
for section in document.sections:
    print(section.label, section.method, section.text)
print(document.to_json())
```

Text and JSON keep Unicode characters. JSON contains ordered sections (Word paragraphs and tables, Excel sheets, PDF pages or images) and extraction warnings. Tables are tab-separated with CSV quoting. XLSX formulas are returned as expressions by default; use `--cached-values` for stored values, which may be missing or stale.

## Supported formats and current limits

| Format | Extraction |
| --- | --- |
| DOCX | Main body paragraphs and tables in document order |
| XLSX | Worksheet text and cell values/formulas, including hidden worksheets |
| PDF | Existing text; optional OCR of empty-text pages or all pages |
| PNG, JPEG, WebP | Optional OCR (first frame only; EXIF orientation corrected) |
| TIFF | Optional OCR of every page, in order |
| TXT, Markdown, CSV, TSV | UTF-8 text |

The toolkit extracts content, not a visual facsimile. It does not preserve page layout, drawings, headers, footers, nested tables, styling, or embedded document images. Legacy DOC/XLS and encrypted PDFs are unsupported. Auto OCR handles pages with no extracted text; for partially scanned pages use always mode. OCR uses 300 DPI for ordinary PDF pages where the pixel cap permits it, and requires every requested language pack (no silent fallback). Quality varies by scan and installed language data. Review results before relying on them in official documents.

Input files are read only. The CLI never overwrites an existing output file. There are basic file, Office archive, page, cell and image limits, plus an OCR timeout. These are not a sandbox: process untrusted files in a restricted environment, with updated dependencies.

## Development

```sh
python -m pip install ".[ocr]" reportlab
python -m unittest discover -s tests -v
```

Tests build synthetic documents in temporary directories; real personal or government documents are not included. Multilingual tests require Tesseract, the `kaz`, `rus`, and `eng` language packs, and a DejaVu Sans font. Set `TILDOCS_REQUIRE_MULTILINGUAL_OCR=1` to make missing prerequisites a test failure, as in CI.

The suite executes the real OCR engine against Kazakh PNG, Russian JPEG, mixed-language transparent PNG, EXIF-rotated photo, multi-page TIFF, and a PDF with native text plus a scanned page. It checks required phrases/dates, section order, and a character error rate (CER) of at most 5% on these controlled fixtures. This is a regression test, not an accuracy guarantee for handwriting, degraded scans, or arbitrary documents.

## Comparative evaluation

See [the reproducible OCR benchmark](benchmarks/README.md) for an honest comparison with raw and independently normalized Tesseract.

## Roadmap

- Improve extraction of mixed-layout and scanned PDFs.
- Extend the OCR corpus with rotated, degraded and small-font public-domain/synthetic documents; report CER by language.
- Add batch extraction and richer structured table export.
- Collect feedback from users working with multilingual documents.

Contributions and reproducible bug reports are welcome. Use synthetic documents when opening issues. MIT licensed; third-party dependencies retain their own licenses.
