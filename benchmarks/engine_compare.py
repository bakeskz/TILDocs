"""Optional CPU OCR comparison. Synthetic data only. RapidOCR weights must be cached."""
import argparse
import importlib.metadata as md
import json
from pathlib import Path
import resource
import statistics
import tempfile
import time

from PIL import Image, ImageOps
from tildocs import extract
from ocr_compare import CASES, VARIANTS, LANG, fixture, score

HOLDOUT = [
    ("kk-act", "ӨКІМ № 089\nӘкімнің өкіміне 2027 жылғы 22 қаңтарда қол қойылды.\nҚызметтік міндеттерді атқару мерзімі: 5 жұмыс күні.", ["089", "22 қаңтарда", "5 жұмыс күні"]),
    ("kk-report", "ЖЫЛДЫҚ ЕСЕП\nЖұмыстың орындалуы: 76,5 пайыз.\nӨткізілген іс-шаралар саны: 19.\nЕскертпе: қайталанған деректер енгізілмеді.", ["76,5", "19", "қайталанған"]),
    ("ru-contract", "ДОГОВОР № 109-Б\nДата регистрации: 04.03.2027.\nСумма: 123 450 тенге 00 тиын.\nСрок действия: до 31.12.2027.", ["109-Б", "04.03.2027", "123 450", "31.12.2027"]),
    ("ru-kk-table-text", "АРХИВ / МҰРАҒАТ № 73\nЛист 1 / 1-бет\nВсего 8 приложений / 8 қосымша\nСверено / Тексерілді: 09.06.2027.", ["73", "1-бет", "8 қосымша", "09.06.2027"]),
    ("kk-ru-money", "ТӨЛЕМ / ОПЛАТА\nҚалдық / Остаток: 86 004 теңге.\nКүні / Дата: 15.05.2027\nҚұжаттың коды / Код: 26-Р.", ["86 004", "15.05.2027", "26-Р"]),
    ("kk-ru-en", "ӨТІНІШ / REQUEST\nТіркеу / Registration: KZ-7310\nКүні / Date: 02.11.2027\nМәртебесі / Status: Accepted.", ["KZ-7310", "02.11.2027", "Accepted"]),
]


def rapid_engine():
    from rapidocr import EngineType, LangDet, LangRec, ModelType, OCRVersion, RapidOCR
    return RapidOCR(params={
        "Det.engine_type": EngineType.ONNXRUNTIME,
        "Det.lang_type": LangDet.CH,
        "Det.model_type": ModelType.MOBILE,
        "Det.ocr_version": OCRVersion.PPOCRV5,
        "Rec.engine_type": EngineType.ONNXRUNTIME,
        "Rec.lang_type": LangRec.CYRILLIC,
        "Rec.model_type": ModelType.MOBILE,
        "Rec.ocr_version": OCRVersion.PPOCRV5,
    })


def rapid_text(engine, path):
    with Image.open(path) as image:
        normalized = ImageOps.exif_transpose(image).convert("RGB")
        result = engine(normalized)
        return " ".join(result.txts or ())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--method", choices=("tildocs", "rapidocr"), required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    t0 = time.perf_counter()
    engine = rapid_engine() if a.method == "rapidocr" else None
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for group, cases, variants in (("baseline", CASES, VARIANTS),
                ("holdout", HOLDOUT, ("clean", "skew_blur", "phone_exif"))):
            for key, reference, fields in cases:
                for variant in variants:
                    source = fixture(reference, variant, root / f"{group}-{key}-{variant}.png")
                    start = time.perf_counter()
                    observed = (rapid_text(engine, source) if engine else
                                extract(source, ocr="auto", language=LANG).text)
                    elapsed = time.perf_counter()-start
                    rows.append({"group": group, "fixture": key, "variant": variant,
                                 **score(reference, observed, fields),
                                 "seconds": round(elapsed, 4)})
    def summarize(items):
        return {"cer": sum(x["char_errors"] for x in items)/sum(x["reference_chars"] for x in items),
                "fields_ok": sum(x["fields_ok"] for x in items),
                "fields_total": sum(x["fields_total"] for x in items),
                "median_seconds": statistics.median(x["seconds"] for x in items)}
    res = {"method": a.method, "versions": {x: md.version(x) for x in ("rapidocr","onnxruntime","Pillow")},
           "summary": {group: summarize([r for r in rows if r["group"]==group])
                       for group in ("baseline","holdout")},
           "by_fixture": {key: summarize([r for r in rows if r["fixture"]==key])
                          for key in sorted({r["fixture"] for r in rows})},
           "rows": rows, "elapsed_seconds": time.perf_counter()-t0,
           "peak_rss_self_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
           "peak_rss_largest_child_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump(res,f,ensure_ascii=False,indent=2)
    print(json.dumps({k:v for k,v in res.items() if k!="rows"},ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
