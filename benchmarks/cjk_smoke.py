"""Synthetic CJK smoke test; install chi_sim, chi_tra and eng Tesseract language packs."""
from pathlib import Path
import tempfile
import json
from PIL import Image, ImageDraw, ImageFont
from tildocs import extract,list_ocr_languages
from ocr_compare import score

cases=[
 ("chi_sim","文件登记编号：2027-045\n申请日期：2027年2月18日\n附件：共3页。",["2027-045","2月18日","3页"]),
 ("chi_tra","文件登記編號：2027-046\n申請日期：2027年3月19日\n附件：共5頁。",["2027-046","3月19日","5頁"]),
 ("chi_sim+eng","合同编号：CN-803\nDocument date: 2027-04-02\n付款金额：1200 元。",["CN-803","2027-04-02","1200"]),
 ("chi_tra+eng","合約編號：TW-908\nInvoice total: 3200 TWD\n檢查完成。",["TW-908","3200 TWD","檢查完成"])
]
if __name__=="__main__":
 missing={"chi_sim","chi_tra","eng"}-set(list_ocr_languages())
 if missing: raise RuntimeError(f"Missing {missing}")
 fontpath="/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"
 out=[]
 with tempfile.TemporaryDirectory() as td:
  for idx,(lang,reference,fields) in enumerate(cases):
   f=ImageFont.truetype(fontpath,46,index=2 if lang.startswith("chi_sim") else 3)
   im=Image.new("RGB",(1400,315),"white")
   ImageDraw.Draw(im).multiline_text((35,25),reference,font=f,fill="black",spacing=15)
   path=Path(td)/f"case{idx}.png"; im.save(path)
   observed=extract(path,ocr="auto",language=lang).text
   base=score(reference,observed,fields)
   # CJK OCR commonly inserts inter-character spaces; report both raw and compact CER.
   compact=score("".join(reference.split()),"".join(observed.split()),["".join(x.split()) for x in fields])
   out.append({"language":lang,"reference":reference,"observed":observed,"raw":base,"compact":compact})
 print(json.dumps(out,ensure_ascii=False,indent=2))
