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

## Second-engine and mixed-layout comparison — 2027-01-02

We evaluated the **same 30 synthetic image fixtures** against RapidOCR 3.10.1
(ONNX Runtime 1.32.0 CPU, PP-OCRv5 mobile Cyrillic recognition and mobile
detection, existing v2 orientation model) and added 18 held-out synthetic
images (six new document texts × clean/skew-blur/EXIF rotation). Both
methods correct EXIF orientation. The same exact-character/critical-fragment
scoring is used. The benchmark is not an independently sampled office corpus.

| Method | 30 baseline CER | Baseline fragments | 18 holdout CER | Holdout fragments |
| --- | ---: | ---: | ---: | ---: |
| TILDocs + Tesseract | 0.81% | 109/110 | 3.25% | 59/60 |
| RapidOCR PP-OCRv5 Cyrillic | 7.95% | 104/110 | 12.47% | 57/60 |

On this cloud CPU, the median single-image times were 0.193/0.176 s (TILDocs baseline/holdout) versus 0.407/0.365 s (RapidOCR). TILDocs parent peak RSS was 29 MiB and its largest child was 48 MiB; RapidOCR peak RSS was 578 MiB. These are one-host measurements, not a guarantee on Windows.

RapidOCR sometimes substitutes visually similar Latin and Cyrillic letters,
especially in Kazakh documents. Its location-aware recognition did much
better on a separate **mixed PDF** containing a real text-layer registration
number and a rasterized bilingual table: 9/9 cells recognized in their
correct known positions, compared with TILDocs auto mode silently returning
only the native header, and always mode missing all table cells. Known
fixture cell boundaries are used for scoring only; this is **not** a claim
that RapidOCR reconstructs arbitrary tables. See the synthetic
[mixed PDF output](results/2027-01-02-mixed-pdf.json).

The measured result suggests keeping Tesseract as the lightweight default
for plain text and evaluating a layout-aware fallback for mixed
pages/tables, rather than replacing it wholesale. A 96.2 MiB synthetic
38-page A3 PDF was already rejected by TILDocs's intentional 50 MiB input
limit; no large-document success or throughput is claimed.

### Optional reproduction (Linux CPU)

In a separate environment with TILDocs OCR dependencies and Tesseract
kaz/rus/eng installed, add the optional benchmark-only packages:

```sh
python -m pip install rapidocr==3.10.1 onnxruntime==1.32.0 PyMuPDF==1.26.6 reportlab==4.4.10
python benchmarks/engine_compare.py --method tildocs --output tesseract-results.json
python benchmarks/engine_compare.py --method rapidocr --output rapidocr-results.json
python benchmarks/mixed_pdf_compare.py --output mixed-results.json
```

Run the two OCR methods sequentially in separate processes with no
competing benchmarks; the Linux RSS figures are process maxima, not a
sum of simultaneously active child and parent memory. On first invocation
RapidOCR downloads its published models (detector 4.60 MB, recognizer
7.70 MB); subsequent test runs used cached weights, and no document was
sent to a service. Platform-specific package installation also affects
reproducibility. Model checksums, per-fixture errors and timings:

- [TILDocs](results/2027-01-02-tildocs.json)
- [RapidOCR](results/2027-01-02-rapidocr.json)
- [model SHA-256](results/2027-01-02-model-sha256.json)

RapidOCR model routing: [official model list](https://rapidai.github.io/RapidOCRDocs/main/en/model_list/).

### Chinese compatibility (limited smoke test)

Using official Tesseract tessdata_fast 4.1.0 chi_sim/chi_tra/eng packs and
Noto Serif CJK, both simplified and traditional scripts worked in the
existing language option (no core changes). Four synthetic samples, two
mixed with English: 11/12 exact expected fragments, but a Chinese sentence
was omitted and individual characters misrecognized. Not production
validation.

```sh
# Linux: install tesseract-ocr-chi-sim, tesseract-ocr-chi-tra, tesseract-ocr-eng
# and fonts-noto-cjk using your package manager.
python benchmarks/cjk_smoke.py
```

[Chinese smoke test details](results/2027-01-02-cjk.json) include raw
and whitespace-compacted CER. All references and output are synthetic.
