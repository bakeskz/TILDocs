# OCR comparison: RU/KK/EN, 2027-01-01

This comparison evaluates TILDocs 0.2.0 as a **document-processing wrapper**, not as a new OCR model. Six synthetic work-document texts (Kazakh, Russian, mixed Kazakh/Russian and Kazakh/Russian/English) are rendered in five conditions: clean, smaller font, reduced contrast, skew/blur, and phone JPEG with EXIF rotation. No personal or government files are included.

## Reproduce

Install `tildocs[ocr]` from source, Tesseract with `kaz`, `rus`, `eng`, and DejaVu Sans. Run:

```sh
python benchmarks/ocr_compare.py --output benchmark.json
```

The output path must not already exist. The script generates the same 30 fixtures locally and rotates evaluation order across three methods:

- **Raw Tesseract:** CLI on the original image.
- **Normalized Tesseract:** independent Pillow EXIF correction and RGB conversion before running the same engine.
- **TILDocs:** public `extract()` API with OCR enabled.

All use the same engine and language packs, `kaz+rus+eng`. CER is total edit distance divided by total reference characters after Unicode NFC and whitespace normalization; punctuation and case are not ignored. Critical fragment counts are exact substring matches in normalized recognized text (not structured field extraction). Timings are single wall-clock measurements per case, not hardware-independent performance guarantees.

## Observed results

Tesseract 5.5.0; Python 3.12.16; Pillow 13.0.0; local cloud CPU; Kazakh and Russian language data from official tessdata_fast 4.1.0, English from installed Tesseract data. No network during recognition.

| Method | Weighted CER (lower better) | Critical fragments preserved | Median seconds/image |
| --- | ---: | ---: | ---: |
| Raw Tesseract | 18.83% | 88/110 | 0.192 |
| Normalized Tesseract | 0.81% | 109/110 | 0.203 |
| TILDocs 0.2.0 | 0.81% | 109/110 | 0.220 |

For the six EXIF-rotated phone images, raw Tesseract had 90.23% CER; both normalized Tesseract and TILDocs had 0.14% CER. On the other four conditions the recognition error scores are equal across all three methods. One critical fragment was missed on a skewed/blurry Russian fixture even after normalization.

**Interpretation:** TILDocs makes preprocessing automatic, but provides no demonstrated intrinsic OCR-accuracy advantage over correctly normalized Tesseract. On this corpus it adds modest wrapper overhead. The results are controlled synthetic measurements, not independent real-world benchmarks or a guarantee of accuracy. Docling/PaddleOCR, complex tables, heavily degraded scans, actual office deployment and peak RAM were not evaluated yet.

The complete row-level measurements are available in [results/2027-01-01-tesseract.json](results/2027-01-01-tesseract.json).

Next: compare the same fixtures against another local OCR engine, add harder layout/table samples, and evaluate end-to-end batch workflows (not just plain recognition).
