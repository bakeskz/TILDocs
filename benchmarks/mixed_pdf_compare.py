"""Synthetic mixed PDF diagnostic: native header and nine raster table cells."""
import argparse
import json
from pathlib import Path
import tempfile
import time

import fitz
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from tildocs import extract
from engine_compare import rapid_engine

CELLS = [["Атауы / Название","Саны","Мерзімі"],
         ["Құжаттар","12","19.02.2027"],["Отчёты","34","21.02.2027"]]
XS = [45,700,900,1500]
YS = [200,355,510,665]

def make_fixture(p):
    image=Image.new("RGB",(1550,850),"white")
    d=ImageDraw.Draw(image)
    font=ImageFont.truetype("DejaVuSans.ttf",48)
    d.text((65,60),"Күні / Дата: 17.02.2027",font=font,fill="black")
    for x in XS:
        d.line((x,YS[0],x,YS[-1]),fill="black",width=4)
    for y in YS:
        d.line((XS[0],y,XS[-1],y),fill="black",width=4)
    for i,row in enumerate(CELLS):
        for j,value in enumerate(row):
            d.text((XS[j]+25,YS[i]+38),value,font=font,fill="black")
    c=canvas.Canvas(str(p),pagesize=A4)
    c.setFont("Helvetica",18)
    c.drawString(45,780,"REGISTRATION NO: 2027-014")
    c.drawImage(ImageReader(image),30,410,width=535,height=293)
    c.showPage()
    c.save()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/"mixed.pdf"
        make_fixture(path)
        tildocs={}
        for mode in ("auto","always"):
            start=time.perf_counter()
            output=extract(path,ocr=mode,language="kaz+rus+eng")
            tildocs[mode]={"text":output.text,"seconds":time.perf_counter()-start,
                          "warnings":output.warnings}
        engine=rapid_engine()
        with fitz.open(path) as doc:
            page=doc[0]
            start=time.perf_counter()
            pix=page.get_pixmap(matrix=fitz.Matrix(200/72,200/72),alpha=False)
            result=engine(Image.frombytes("RGB",(pix.width,pix.height),pix.samples))
            elapsed=time.perf_counter()-start
            # Known fixture boundaries: only compare positions; not generic reconstruction.
            grid=[[[] for _ in range(3)] for _ in range(3)]
            for box,text in zip(result.boxes,result.txts):
                cx,cy=box.mean(axis=0)
                ix=(cx*72/200-30)/535*1550
                iy=(cy*72/200-(page.rect.height-410-293))/293*850
                for i in range(3):
                    for j in range(3):
                        if XS[j]<=ix<XS[j+1] and YS[i]<=iy<YS[i+1]:
                            grid[i][j].append((float(ix),text))
            observed=[[" ".join(s for x,s in sorted(cell)) for cell in row] for row in grid]
            payload={"native_header":page.get_text().strip(),"tildocs":tildocs,
                     "rapidocr_text":list(result.txts),"expected_cells":CELLS,
                     "observed_cells_given_known_grid":observed,
                     "exact_cells":sum(CELLS[i][j]==observed[i][j] for i in range(3) for j in range(3)),
                     "total_cells":9,"elapsed_seconds":elapsed,
                     "note":"Known fixture cell boundaries used only for scoring; not generic table extraction."}
    with args.output.open("x",encoding="utf-8") as f: json.dump(payload,f,ensure_ascii=False,indent=2)
    print(json.dumps(payload,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
