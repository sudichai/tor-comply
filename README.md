# tor-comply 🛡️

ชุดเครื่องมือสำหรับทำ **ตาราง Comply ของงานราชการไทย** (TOR / ผนวก ก.) ให้ "ตรวจสอบได้จริง"
ไม่ใช่แค่ติ๊กถูก

หัวใจมีสองอย่างที่ต้องสอดคล้องกันตลอด:

- 📊 **ไฟล์ Excel** — ทุก verdict ต้องอ้างอิงได้ว่าเอามาจากไฟล์ไหน หน้าไหน
- 📄 **ไฟล์ PDF หลักฐาน** — ทุกกรอบแดงต้องโยงกลับไปถึงเลขข้อใน TOR

ถ้าสองอย่างนี้ไม่ตรงกัน กรรมการตรวจจะเจอทันที และนั่นคือจุดที่แพ้มักเกิดขึ้น

---

## 🎯 ทำอะไรได้บ้าง

| ขั้น | สคริปต์ | ได้อะไร |
|---|---|---|
| ดึงข้อกำหนดจาก TOR | `scripts/tor_extract.py` | `tor.json` — เลขข้อครบ รวมข้อที่ใช้ auto-numbering ใน Word |
| เช็ค และ/หรือ | `scripts/comply_build.py analyze` | ข้อไหนมี "และ" หลายส่วนแต่หลักฐานไม่ครบ |
| สำรวจหลักฐานที่มี | `scripts/comply_build.py inventory` | มี datasheet อะไรของรุ่นที่เสนอ และพิสูจน์อะไรได้บ้าง |
| เช็คคำอังกฤษแบบคำต่อคำ | `scripts/term_match.py` | `Service Port`, `Hot Swap`, `REST API` ต้องมีบนหน้าที่อ้างจริง |
| วาดกล่อง + รวม PDF | `scripts/annotate_evidence.py` | กรอบแดง เลขข้อ ไฮไลต์ เลขหน้า เป็น annotation จริง แก้ไขได้ใน Foxit/Acrobat |
| สร้างตาราง | `scripts/comply_build.py house` | ตาราง 6 คอลัมน์ + สรุปสูตร + ชีตช่องว่าง + BOM |
| ตรวจก่อนส่ง | `scripts/review_comply.py`, `coverage_check.py` | verdict, การอ้างอิง, BOM, กล่องวางถูกที่ |

---

## ✨ กติกาที่ทำให้เอกสาร "ป้องกันได้"

1. **ไม่มีหลักฐาน = ไม่มี Comply** — ต้องมีไฟล์ + หน้า ไม่อย่างนั้นใช้ `ต้องตรวจสอบ` แล้วเขียนในช่องว่างว่าต้องขออะไร
2. **verdict มีแค่สามค่า** — `Comply` / `ไม่ Comply` / `ต้องตรวจสอบ` ไม่มี `ดีกว่า` ไม่มี `Comply บางส่วน`
3. **"และ" คือต้องครบทุกส่วน, "หรือ" คือขออย่างใดอย่างหนึ่ง** — ถ้าเป็น "หรือ" ต้องเขียนในหมายเหตุว่ายื่นทางไหน
4. **หนึ่งหลักฐาน หนึ่งการอ้างอิง** — ช่องเอกสารอ้างอิงใส่แค่ `evidence-....pdf (น.7)` จบ ไม่มีคำอธิบายต่อท้าย
5. **ห้ามแต่งตัวเลข** — คัดลอกจากต้นฉบับแล้วอ่านเทียบซ้ำอีกรอบก่อน save

---

## 📦 ติดตั้ง

ต้องมี Python 3.9 ขึ้นไป

```bash
git clone https://github.com/sudichai/tor-comply.git ~/.claude/skills/tor-comply
python3 -m pip install -r ~/.claude/skills/tor-comply/requirements.txt
python3 ~/.claude/skills/tor-comply/scripts/doctor.py
```

บน Windows วางไว้ที่ `C:\Users\<ชื่อคุณ>\.agents\skills\tor-comply` แล้วรัน
`python scripts\doctor.py`

`doctor.py` จะบอกตรง ๆ ว่าขาดอะไร:

```
tor-comply environment check - Windows 11

  python      PASS  3.12.14 (Windows)
  openpyxl    PASS  3.1.5
  PyMuPDF     FAIL  missing - python -m pip install pymupdf
  python-docx PASS  1.2.0
  Thai font   PASS  C:\Windows\Fonts\THSarabunNew.ttf
  console     PASS  utf-8
  write access PASS  C:\work\tor-2026

1 required item(s) missing.
```

---

## ⚡ ใช้งานจริง

สกิลจะถามก่อนทุกครั้งว่าจะเอาแบบไหน:

- 🗺️ **map only** — จับคู่ข้อกำหนดกับหลักฐานให้ พร้อมเลขหน้า ให้คุณตัดสิน verdict เอง
- 🚀 **full** — ทำครบ: verdict, annotate หลักฐาน, รวม PDF, ชีตช่องว่าง

```bash
python scripts/tor_extract.py "TOR.docx" -o tor.json
python scripts/comply_build.py analyze --rows rows.json
python scripts/comply_build.py house --rows rows.json --out comply-client.xlsx --mode full
python scripts/review_comply.py --xlsx comply-client.xlsx --folder . --previews
```

ข้อมูลที่ต้องเขียนเองมีไฟล์เดียวคือ `rows.json`:

```json
[
  {
    "id": "4.2.3.1",
    "requirement": "Firewall Throughput ไม่น้อยกว่า 60 Gbps",
    "status": "Comply",
    "evidence": "evidence-NSF-2100A-4.2.3-2026-12-02.pdf (น.7)",
    "note": "เกินเกณฑ์: 70 vs 60 Gbps",
    "tech": "ตาม datasheet น.1 ระบุ Firewall Throughput 70 Gbps"
  }
]
```

ช่อง `evidence` ใส่แค่ไฟล์กับหน้า ส่วนคำอธิบายและตัวเลขที่ยกมาอ้างให้ไปอยู่ใน `tech`

---

## 📋 หน้าตาตาราง

| คอลัมน์ | หัวตาราง | ใส่อะไร |
|---|---|---|
| A | ลำดับ | เลขข้อ |
| B | รายละเอียดคุณลักษณะเฉพาะ | ข้อกำหนดจาก TOR |
| C | ผลการพิจารณา | verdict สามค่า |
| D | เอกสารอ้างอิง / หลักฐาน | `evidence-*.pdf (น.N)` |
| E | หมายเหตุ | เงื่อนไข, licence, ส่วนที่ยังขาด, ทางเลือกที่ยื่น |
| F | คำอธิบายเชิงเทคนิค | กลไกที่ทำให้ผ่าน + ข้อความที่ยกมาจาก datasheet |

คอลัมน์ F เอาออกได้ด้วย `--no-tech` และเปลี่ยน verdict เป็นภาษาไทยทั้งชุดได้ด้วย `--vocab th`

---

## 🧰 คำสั่งที่ใช้บ่อย

| งาน | คำสั่ง |
|---|---|
| ดึงข้อกำหนด | `python scripts/tor_extract.py tor.docx -o tor.json` |
| เช็ค และ/หรือ | `python scripts/comply_build.py analyze --rows rows.json` |
| ดูหลักฐานใน KB | `python scripts/comply_build.py inventory --kb <dir> --product <name>` |
| เช็คคำอังกฤษ | `python scripts/term_match.py --rows rows.json --terms terms.json --sources references --strict` |
| วาดกล่อง + รวม PDF | `python scripts/annotate_evidence.py job.json` |
| สร้างตาราง | `python scripts/comply_build.py house --rows rows.json --out out.xlsx --mode full` |
| เติมผนวก ก. ของลูกค้า | `python scripts/comply_build.py mirror --template t.xlsx --section 4.2.3 --rows rows.json --out out.xlsx --mode map` |
| ตรวจทั้งชุด | `python scripts/review_comply.py --xlsx out.xlsx --folder . --previews` |

---

## 🩺 ถ้าย้ายไปเครื่องอื่น

ตัวนี้ทำให้รันข้ามเครื่องได้ ไม่ผูกกับเครื่องคนเขียน:

- 🖥️ ตรวจสภาพเครื่องก่อนเริ่มด้วย `doctor.py`
- 🔤 บังคับ UTF-8 บน console ภาษาไทยไม่พัง
- ✍️ หาฟอนต์ไทยอัตโนมัติ (Windows / macOS / Linux) กำหนดเองได้ที่ `TOR_COMPLY_FONT_FILE`
- 🎨 ชื่อฟอนต์ใน Excel เปลี่ยนได้ที่ `TOR_COMPLY_FONT_NAME` (ค่าเริ่มต้น `TH Sarabun New`)
- 🧩 ขาดไลบรารีเมื่อไหร่ บอกคำสั่ง `pip install` ทันที ไม่โยน traceback ให้เดา

---

## 📁 โครงสร้าง

```
SKILL.md                     กติกา + ขั้นตอน + QA gate
reference/                   กติกา verdict, รูปแบบตาราง, วิธี annotate
scripts/
  _bootstrap.py              UTF-8, เช็คไลบรารี, หาฟอนต์ข้าม OS
  doctor.py                  ตรวจความพร้อมของเครื่อง
  tor_extract.py             TOR docx/pdf -> ข้อกำหนด
  comply_build.py            สร้าง / เติม / ตรวจ / วิเคราะห์ / BOM
  term_match.py              เช็คคำอังกฤษบนหน้าที่อ้าง
  annotate_evidence.py       กรอบ เลขข้อ ไฮไลต์ รวมไฟล์
  coverage_check.py          เช็คว่าคำสำคัญถูกไฮไลต์ครบไหม
  review_comply.py           ตรวจ 4 ด้านก่อนส่ง
```

---

## ⚠️ ข้อจำกัดที่ควรรู้

- ต้องมี **PyMuPDF** ถึงจะวาดกล่องและรวม PDF ได้ (สร้าง Excel ได้โดยไม่ต้องมี)
- ถ้าเครื่องไม่มีฟอนต์ไทย ไฟล์ PDF จะยังสร้างได้ แต่ข้อความไทยจะกลายเป็นกล่อง — `doctor.py` เตือนไว้แล้ว
- คำว่า `น.` และชุด verdict ไทยผูกกับรูปแบบ TOR ราชการไทย ถ้าไปใช้กับงานต่างประเทศต้องแก้
- ยังไม่มีไฟล์ `LICENSE` — ถ้าจะเอาไปใช้ต่อนอกทีม คุยกับเจ้าของก่อนนะครับ

---

สร้างจากงาน presales / bid จริง 😄 ถ้าเจอบั๊กหรืออยากได้คอลัมน์เพิ่ม เปิด issue ได้เลย
