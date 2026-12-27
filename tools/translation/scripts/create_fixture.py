from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt

root = Path(__file__).resolve().parents[1]
source = root / "input" / "Mind-Fu-workflow-sample.docx"
doc = Document()
section = doc.sections[0]
section.top_margin = Inches(0.8)
section.bottom_margin = Inches(0.8)

title = doc.add_heading("Mind-Fu: a practical model of the mind", 0)
title.runs[0].font.name = "Aptos Display"
doc.add_paragraph("Workflow validation sample", style="Subtitle")

doc.add_heading("The manager and the modules", 1)
p = doc.add_paragraph()
p.add_run("The manager ").bold = True
p.add_run("does not control every signal. It helps the modules recover coherence and choose an intention.")

p = doc.add_paragraph()
p.add_run("Nothing happens.").bold = True
p.add_run(" Try again tomorrow.")

p = doc.add_paragraph()
p.add_run("Summary").bold = True
p.add_run(": Observe the result.")
doc.add_paragraph("Body Scanning, Inner Dialog, and Bass Line are named techniques.")
doc.add_paragraph("Troubleshooting: –")
doc.add_paragraph("Use feedback from each experiment to explore stress-related pain, subtle sensations, and subtle matter.")
doc.add_paragraph("Sweeping is a named technique.")
doc.add_paragraph("Ordinary sweeping is just a movement.")
doc.add_paragraph("The 3 Domains Model links the Psychological domain, Subtle domain, and Physical domain.")
doc.add_paragraph("See Recognizing subtle sensations above.")
doc.add_paragraph("Make your practice something to look forward to.")
doc.add_paragraph("Try Increasingly complex breathing.")

doc.add_heading("A simple practice", 1)
doc.add_paragraph("Notice the signal before adding an explanation.", style="List Bullet")
doc.add_paragraph("Place the unresolved question in the Backlog.", style="List Bullet")
doc.add_paragraph("Return attention to what can be done now.", style="List Bullet")

table = doc.add_table(rows=1, cols=2)
table.style = "Light Shading Accent 1"
table.rows[0].cells[0].text = "Concept"
table.rows[0].cells[1].text = "Working meaning"
for left, right in [("Release", "Letting go of an unnecessary demand"), ("Practice", "Repeated contact with lived experience")]:
    cells = table.add_row().cells
    cells[0].text, cells[1].text = left, right

footer = section.footer.paragraphs[0]
footer.text = "Mind-Fu translation workflow — validation sample"
footer.runs[0].font.size = Pt(8)
doc.save(source)
print(source)
