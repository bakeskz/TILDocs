# TILDocs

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
tesseract --list-langs
```

On Windows, install Tesseract, place its executable on PATH, and ensure the three language data files are installed. No OCR data is bundled.

## CLI

```sh
tildocs notice.docx
tildocs report.xlsx --format json -o report.json
tildocs scan.pdf --ocr auto --lang kaz+rus+eng -o scan.txt
tildocs photo.jpg --ocr always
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
| PNG, JPEG, WebP, TIFF | Optional OCR (first frame only) |
| TXT, Markdown, CSV, TSV | UTF-8 text |

This is a first release. It does not preserve page layout, drawings, headers, footers, nested tables, styling, or embedded document images. Legacy DOC/XLS and encrypted PDFs are unsupported. Auto OCR handles pages with no extracted text; for partially scanned pages use always mode. OCR quality varies by scan and installed language data. Review results before relying on them in official documents.

Input files are read only. The CLI never overwrites an existing output file. There are basic file, Office archive, page, cell and image limits, plus an OCR timeout. These are not a sandbox: process untrusted files in a restricted environment, with updated dependencies.

## Development

```sh
python -m pip install ".[ocr]" reportlab
python -m unittest discover -s tests -v
```

Tests build synthetic documents in temporary directories; real personal or government documents are not included. OCR tests require Tesseract with the English language pack; Kazakh and Russian OCR need their respective packs.

## Roadmap

- Improve extraction of mixed-layout and scanned PDFs.
- Add repeatable Kazakh and Russian OCR fixtures and quality measures.
- Add batch extraction and richer structured table export.
- Collect feedback from users working with multilingual documents.

Contributions and reproducible bug reports are welcome. Use synthetic documents when opening issues. MIT licensed; third-party dependencies retain their own licenses.
