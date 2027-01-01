"""Reproducible, synthetic RU/KK OCR comparison against the same Tesseract engine.

Run from the repository root with tildocs[ocr] installed and the DejaVu Sans
font plus Tesseract's kaz, rus, and eng packs. No files or network services
are needed beyond local dependencies. This measures the wrapper, not a new
OCR model. Generated documents carry no real personal data.
"""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import re
import statistics
import subprocess
import tempfile
import time
import unicodedata

from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps
from tildocs import extract, list_ocr_languages, __version__

LANG = "kaz+rus+eng"
CASES = [
    ("kk-memo", "ҚЫЗМЕТТІК ЖАЗБА № 427\n"
     "Құжат 2027 жылғы 18 ақпанда тіркелді.\n"
     "Өтініш бойынша мәліметтер тексерілді.\n"
     "Қосымша: 3 парақ.", ["427", "18 ақпанда", "3 парақ"]),
    ("kk-order", "БҰЙРЫҚ ЖОБАСЫ № 56\n"
     "Қызметкерге 2027 жылғы 4 наурыздан\n"
     "17 наурызға дейін демалыс берілсін.\n"
     "Ұзақтығы: 14 күнтізбелік күн.", ["56", "4 наурыз", "17 наурыз", "14"]),
    ("ru-memo", "СЛУЖЕБНАЯ ЗАПИСКА № 715\n"
     "Принято к рассмотрению 8 апреля 2027 года.\n"
     "Срок исполнения: 20 апреля.\n"
     "Приложение: 5 листов.", ["715", "8 апреля", "20 апреля", "5 листов"]),
    ("ru-order", "ПРОЕКТ РАСПОРЯЖЕНИЯ № 38\n"
     "Период: с 3 мая по 16 мая 2027 года.\n"
     "Количество: 14 календарных дней.\n"
     "Размер доплаты: 25 процентов.", ["38", "3 мая", "16 мая", "25 процентов"]),
    ("kk-ru-mixed", "ӨТІНІШ / ЗАЯВЛЕНИЕ № 207\n"
     "2027 жылғы 9 маусым — 9 июня 2027 года.\n"
     "Құжат қабылданды / Документ принят.\n"
     "Қосымша / Приложение: 2 парақ / листа.", ["207", "9 маусым", "9 июня", "2 парақ"]),
    ("kk-ru-en-mixed", "ТІРКЕУ / РЕГИСТРАЦИЯ / REGISTRATION\n"
     "Құжат № 808 / Document No. 808\n"
     "Күні / Date: 17.07.2027\n"
     "Тексерілді / Проверено / Verified", ["808", "17.07.2027", "Verified"]),
]
VARIANTS = ("clean", "small", "low_contrast", "skew_blur", "phone_exif")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(prev[j] + 1, row[-1] + 1, prev[j - 1] + (x != y)))
        prev = row
    return prev[-1]


def fixture(text: str, variant: str, out: Path) -> Path:
    font = ImageFont.truetype("DejaVuSans.ttf", 36)
    image = Image.new("RGB", (1450, 350), "white")
    draw = ImageDraw.Draw(image)
    draw.multiline_text((36, 30), text, font=font, fill="black", spacing=12)
    if variant == "small":
        image = image.resize((725, 175), Image.Resampling.LANCZOS)
    elif variant == "low_contrast":
        image = ImageEnhance.Contrast(image).enhance(0.27).filter(ImageFilter.GaussianBlur(0.7))
    elif variant == "skew_blur":
        image = image.rotate(3, expand=True, fillcolor="white",
                             resample=Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(0.8))
    elif variant == "phone_exif":
        image = image.transpose(Image.Transpose.ROTATE_90)
        exif = image.getexif()
        exif[274] = 6
        jpg = out.with_suffix(".jpg")
        image.save(jpg, quality=70, exif=exif)
        return jpg
    image.save(out)
    return out


def direct(path: Path) -> str:
    return subprocess.run(
        ["tesseract", str(path), "stdout", "-l", LANG],
        capture_output=True, check=True, timeout=90,
    ).stdout.decode("utf-8", errors="replace")


def normalized_direct(path: Path) -> str:
    """Independent baseline with the same obvious EXIF correction applied."""
    with Image.open(path) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
        buf = io.BytesIO()
        image.save(buf, format="PNG")
    return subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", LANG], input=buf.getvalue(),
        capture_output=True, check=True, timeout=90,
    ).stdout.decode("utf-8", errors="replace")


def score(reference, text, fields):
    a, b = norm(reference), norm(text)
    return {"char_errors": distance(a, b), "reference_chars": len(a),
            "fields_ok": sum(f in b for f in fields), "fields_total": len(fields)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="New JSON file, never overwrites")
    args = parser.parse_args()
    missing = set(LANG.split("+")) - set(list_ocr_languages())
    if missing:
        parser.error("Missing Tesseract language packs: " + ", ".join(sorted(missing)))
    data = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for key, reference, fields in CASES:
            for variant in VARIANTS:
                source = fixture(reference, variant, root / f"{key}-{variant}.png")
                # Alternate order to reduce warm-cache bias. Both use the same
                # input bytes, language model, engine and host.
                methods = [("raw_tesseract", direct), ("normalized_tesseract", normalized_direct),
                           ("tildocs", lambda p: extract(p, ocr="auto", language=LANG).text)]
                offset = len(data) % len(methods)
                methods = methods[offset:] + methods[:offset]
                row = {"fixture": key, "variant": variant}
                for name, run in methods:
                    t0 = time.perf_counter()
                    observed = run(source)
                    elapsed = time.perf_counter() - t0
                    row[name] = {**score(reference, observed, fields), "seconds": round(elapsed, 4)}
                data.append(row)
    def summarize(rows, method):
        xs = [r[method] for r in rows]
        return {"cer": round(sum(x["char_errors"] for x in xs) / sum(x["reference_chars"] for x in xs), 4),
                "fields_ok": sum(x["fields_ok"] for x in xs), "fields_total": sum(x["fields_total"] for x in xs),
                "median_seconds": round(statistics.median(x["seconds"] for x in xs), 4)}
    groups = {"all": data, **{v: [r for r in data if r["variant"] == v] for v in VARIANTS},
              **{key: [r for r in data if r["fixture"] == key] for key, _, _ in CASES}}
    result = {"tildocs_version": __version__,
              "tesseract_version": subprocess.run(["tesseract", "--version"], capture_output=True, text=True, check=True).stdout.splitlines()[0],
              "languages": LANG, "cases": len(data),
              "summary": {k: {name: summarize(rows, name) for name in ("raw_tesseract", "normalized_tesseract", "tildocs")} for k, rows in groups.items()},
              "rows": data}
    if args.output:
        with args.output.open("x", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
