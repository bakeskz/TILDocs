# Changelog

## 0.2.0

- Validate that every requested OCR language pack is installed; list available packs with `tildocs --list-languages`.
- Correct EXIF orientation and flatten transparency on a white background.
- Extract each page of multi-page TIFF scans with page-order preservation and limits.
- Render ordinary PDF pages at up to 300 DPI with a rounded bitmap pixel budget.
- Add real Kazakh, Russian and mixed-language OCR regression fixtures and enforce prerequisites in CI.

## 0.1.0

- Local text and JSON extraction from DOCX, XLSX, PDF and UTF-8 text.
- Optional Tesseract OCR for images and scanned PDF pages.
- Configurable Kazakh, Russian and English OCR languages.
- Basic input limits, error reporting and safe output creation.
- Synthetic integration tests and GitHub Actions test configuration.
