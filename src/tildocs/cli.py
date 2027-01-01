"""Command line interface for TILDocs."""
import argparse
from pathlib import Path
import sys
from . import __version__, extract, ExtractionError, list_ocr_languages

def main(argv=None):
    parser = argparse.ArgumentParser(description="Extract document text locally.")
    parser.add_argument("file", type=Path, nargs="?")
    parser.add_argument("--list-languages", action="store_true",
                        help="List installed OCR language packs and exit")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--ocr", choices=["off", "auto", "always"], default="off")
    parser.add_argument("--lang", default="kaz+rus+eng", help="Tesseract languages")
    parser.add_argument("--cached-values", action="store_true", help="Prefer cached XLSX cell values to formula expressions")
    parser.add_argument("-o", "--output", type=Path, help="New UTF-8 output file (will not overwrite)")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    if args.list_languages and args.file:
        parser.error("--list-languages does not accept an input file")
    if not args.list_languages and args.file is None:
        parser.error("provide an input file or --list-languages")
    try:
        if args.list_languages:
            print("\n".join(list_ocr_languages()))
            return 0
        doc = extract(args.file, ocr=args.ocr, language=args.lang, formulas=not args.cached_values)
        result = doc.to_json() if args.format == "json" else doc.text
        if args.output:
            with args.output.open("x", encoding="utf-8") as f:
                f.write(result + "\n")
        else:
            print(result)
        for warning in doc.warnings:
            print(f"Warning: {warning}", file=sys.stderr)
        return 0
    except (ExtractionError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
