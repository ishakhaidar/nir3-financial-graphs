"""Build the source-derived editable NIR-3 report and its matching PDF.

The separate experiment protocol remains a ReportLab PDF. LibreOffice is used
for DOCX-to-PDF rendering without saving/reformatting the editable DOCX.
"""
from pathlib import Path
import re
import json
import os
import shutil
import subprocess
import tempfile
import argparse
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                               PageBreak, PageTemplate, Paragraph, Spacer,
                               Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

root = Path(__file__).resolve().parents[1]
out = root / 'output' / 'reports'
out.mkdir(parents=True, exist_ok=True)
pdfmetrics.registerFont(TTFont('TNR', 'C:/Windows/Fonts/times.ttf'))
pdfmetrics.registerFont(TTFont('TNRBold', 'C:/Windows/Fonts/timesbd.ttf'))
pdfmetrics.registerFontFamily('TNR', normal='TNR', bold='TNRBold', italic='TNR', boldItalic='TNRBold')
width = A4[0] - 42.5*mm
body = ParagraphStyle('Body', fontName='TNR', fontSize=14, leading=21, alignment=TA_JUSTIFY,
                      firstLineIndent=12.5*mm, spaceAfter=6, splitLongWords=True, allowWidows=0, allowOrphans=0)
heading = ParagraphStyle('Heading', parent=body, alignment=TA_CENTER, firstLineIndent=0,
                         spaceBefore=0, spaceAfter=21, keepWithNext=True)
cover = ParagraphStyle('Cover', parent=heading)
sub = ParagraphStyle('Subheading', parent=body, alignment=TA_LEFT, firstLineIndent=0,
                     spaceBefore=15, spaceAfter=10, keepWithNext=True)
caption = ParagraphStyle('Caption', parent=body, fontSize=12, leading=16, alignment=TA_CENTER,
                         firstLineIndent=0, spaceAfter=14)
small = ParagraphStyle('Small', parent=body, fontSize=11, leading=14, firstLineIndent=0, alignment=TA_LEFT)
bibliography = ParagraphStyle('Bibliography', parent=body, fontSize=12, leading=18, firstLineIndent=0, alignment=TA_LEFT)
tocstyle = ParagraphStyle('TOC', parent=body, firstLineIndent=0, fontSize=12, leading=18)


def inline(text):
    text = escape(text)
    text = re.sub(r'`([^`]+)`',r'\1',text)
    text = re.sub(r'\*\*([^*]+)\*\*',r'\1',text)
    text = re.sub(r'\[([^]]+)\]\((https?://[^)]+)\)',r'<link href="\2">\1</link>',text)
    # Keep readable URLs as links, with wrap opportunities supplied by ReportLab.
    return text


class Report(BaseDocTemplate):
    def __init__(self, path):
        super().__init__(str(path), pagesize=A4, leftMargin=30*mm, rightMargin=12.5*mm,
                         topMargin=20*mm, bottomMargin=20*mm,
                         title='Материалы отчёта по НИР-3', author='Рабочие материалы проекта Finance Graph Analyzer')
        frame=Frame(self.leftMargin,self.bottomMargin,self.width,self.height,
                    leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0,id='body')
        self.addPageTemplates(PageTemplate(id='report',frames=frame,onPage=self.furniture))

    def furniture(self, canvas, doc):
        canvas.setFont('TNR',10)
        if doc.page > 1:
            canvas.drawCentredString(A4[0]/2,12*mm,str(doc.page))

    def afterFlowable(self, flowable):
        if isinstance(flowable,Paragraph) and flowable.style.name == 'Heading':
            text=flowable.getPlainText()
            key='section_'+str(self.seq.nextf('heading'))
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text,key,0,False)
            self.notify('TOCEntry',(0,text,self.page,key))


def parse_markdown(path, pagebreak_first=True):
    lines=path.read_text(encoding='utf-8').splitlines()
    result=[]
    i=0
    while i < len(lines):
        line=lines[i].strip()
        i+=1
        if not line: continue
        if line.startswith('# '):
            result.append(PageBreak())
            result.append(Paragraph(inline(line[2:]),heading))
        elif line.startswith('## '):
            result.append(Paragraph(inline(line[3:]),sub))
        elif re.match(r'^\d+\.\s',line):
            result.append(Paragraph(inline(line),body))
        elif line.startswith('!['):
            match=re.match(r'!\[(.*?)\]\((.*?)\)',line)
            label,filename=match.groups()
            image_path=(path.parent/filename).resolve()
            with PILImage.open(image_path) as im: w,h=im.size
            image_width=width
            image_height=image_width*h/w
            if image_height > 130*mm:
                image_width*=130*mm/image_height
                image_height=130*mm
            picture=Image(str(image_path),width=image_width,height=image_height)
            result.append(KeepTogether([Spacer(1,8),picture,Spacer(1,8),Paragraph(inline(label),caption)]))
        elif line.startswith('|'):
            rows=[line]
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append(lines[i].strip()); i+=1
            values=[]
            for row in rows:
                cells=[cell.strip() for cell in row.strip('|').split('|')]
                if all(re.fullmatch(r'[:\- ]+',cell) for cell in cells): continue
                values.append([Paragraph(inline(cell),small) for cell in cells])
            table=Table(values,colWidths=[width/len(values[0])]*len(values[0]),repeatRows=1,hAlign='LEFT')
            table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.5,colors.grey),
                                       ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#edf0f5')),
                                       ('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),
                                       ('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
            result.extend([table,Spacer(1,10)])
        else:
            while i < len(lines) and lines[i].strip() and not lines[i].startswith(('#','![','|')) and not re.match(r'^\d+\.\s',lines[i]):
                line+=' '+lines[i].strip(); i+=1
            result.append(Paragraph(inline(line),bibliography if re.match(r'^\[\d+\]',line) else body))
    return result


def build_main():
    from build_updated_report import main as build_word, OUTPUT
    from map_report_pages import make_page_map
    executable = shutil.which('soffice') or shutil.which('soffice.exe')
    if not executable:
        candidate = Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'LibreOffice/program/soffice.exe'
        if candidate.exists():
            executable = str(candidate)
    if not executable:
        raise RuntimeError('LibreOffice is required to export the editable report as PDF.')
    map_path = root / 'artifacts/report_revision/page_map.json'
    page_map = json.loads(map_path.read_text(encoding='utf-8')) if map_path.exists() else {}
    with tempfile.TemporaryDirectory(prefix='nir3_report_render_') as folder:
        temporary = Path(folder)
        for attempt in range(3):
            build_word(page_map)
            render_dir = temporary / str(attempt)
            render_dir.mkdir()
            profile = (temporary / 'lo_profile').resolve().as_uri()
            command = [executable, '-env:UserInstallation=' + profile, '--headless',
                       '--convert-to', 'pdf:writer_pdf_Export', '--outdir', str(render_dir), str(OUTPUT)]
            completed = subprocess.run(command, capture_output=True, timeout=120,
                                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            pdf = render_dir / (OUTPUT.stem + '.pdf')
            if completed.returncode or not pdf.exists():
                raise RuntimeError('DOCX PDF export failed: ' + completed.stderr.decode(errors='replace'))
            repair_math_export_colors(pdf)
            updated_map = make_page_map(pdf)
            map_path.write_text(json.dumps(updated_map, ensure_ascii=False, indent=2), encoding='utf-8')
            if updated_map == page_map:
                shutil.copyfile(pdf, OUTPUT.with_suffix('.pdf'))
                break
            page_map = updated_map
        else:
            raise RuntimeError('Report pagination did not stabilize after three passes.')


def repair_math_export_colors(pdf):
    """Repair the observed Windows LO auto-color bug only inside tagged formulas.

    Native OMML in DOCX explicitly uses black. This LO installation exports math
    as white on white even with black w:rPr. Change only white formula paint
    operators to black; retain searchable vector math, layout and other graphics.
    """
    from pypdf import PdfWriter
    from pypdf.generic import ContentStream, FloatObject, NameObject
    writer=PdfWriter(clone_from=str(pdf))
    count=0
    for page in writer.pages:
        content=ContentStream(page.get_contents(),writer)
        stack=[]
        for operands,operator in content.operations:
            if operator in {b'BDC',b'BMC'}:
                stack.append((bool(stack) and stack[-1]) or str(operands[0])=='/Formula')
            elif operator==b'EMC':
                if stack:stack.pop()
            elif stack and stack[-1] and operator in {b'rg',b'RG',b'g',b'G'}:
                if all(float(v)==1.0 for v in operands):
                    operands[:]=[FloatObject(0) for _ in operands];count+=1
        page[NameObject('/Contents')]=writer._add_object(content)
    temporary=pdf.with_name(pdf.stem+'_color_checked.pdf')
    with temporary.open('wb') as stream:writer.write(stream)
    temporary.replace(pdf)
    print(f'Corrected {count} white formula paint operators in the PDF export.')


def build_protocol():
    story=parse_markdown(root/'docs/EXPERIMENT_PROTOCOL_RU.md')
    if isinstance(story[0],PageBreak): story.pop(0)
    Report(out/'Experiment_Protocol_RU.pdf').multiBuild(story)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol-only', action='store_true', help='Rebuild the separate experiment protocol instead of the report.')
    args = parser.parse_args()
    if args.protocol_only:
        build_protocol()
        print('Created the experiment protocol PDF.')
    else:
        build_main()
        print('Created the source-derived DOCX and its matching PDF.')
