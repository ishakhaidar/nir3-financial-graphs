"""Restore/update the student's NIR-2 report as an editable NIR-3 DOCX.

Content authority: references/NIR-2.pdf and docs/report_revision/content.md.
The matching supplied DOCX supplies source paragraphs/styles, not sample content.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.table import Table
from docx.text.paragraph import Paragraph
from report_equations import eq
from approved_report_format import apply_approved_format
from report_title_revision import apply_title_and_cover, THESIS_TITLE

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / 'docs/report_revision/content.md'
TEMPLATE = next((ROOT / 'references/templates').glob('4_*.docx'))
ORIGINAL = ROOT / 'references/NIR-2.pdf'
OUTPUT = ROOT / 'output/reports/NIR3_Report_Final_RU.docx'
BASELINE = ROOT / 'artifacts/report_polish/baseline_NIR3_Report_Updated_RU.docx'
EXPECTED_TEMPLATE = 'aac7d67b238729539d749cf5d20150d379a39024b6e4f08c28ffe5f516022e80'
EXPECTED_PDF = '1227f951b043959cfc34352a5984246420e85826dd13e7ee31413dcee3f51f85'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strip_annotations(element):
    # Sample highlighting, stale bookmarks and pagination are not student content.
    for tag in ['bookmarkStart', 'bookmarkEnd', 'lastRenderedPageBreak', 'highlight', 'commentRangeStart', 'commentRangeEnd', 'commentReference']:
        for node in list(element.iter(qn('w:' + tag))):
            node.getparent().remove(node)
    for node in list(element.iter(qn('w:br'))):
        if node.get(qn('w:type')) == 'page':
            node.getparent().remove(node)


def text_in_pattern(paragraph, text):
    """Retain pPr and source run properties; consolidate only the edited slot."""
    run_properties = None
    for run in paragraph.runs:
        if run._r.rPr is not None:
            run_properties = deepcopy(run._r.rPr)
            break
    for child in list(paragraph._p):
        if child.tag != qn('w:pPr'):
            paragraph._p.remove(child)
    run = paragraph.add_run(text)
    if run_properties is not None:
        run._r.insert(0, run_properties)
    strip_annotations(paragraph._p)
    return paragraph


def no_numbering(paragraph):
    ppr = paragraph._p.get_or_add_pPr()
    for old in list(ppr.findall(qn('w:numPr'))):
        ppr.remove(old)
    numpr = OxmlElement('w:numPr')
    numid = OxmlElement('w:numId'); numid.set(qn('w:val'), '0')
    numpr.append(numid); ppr.append(numpr)


def bookmark(paragraph, identifier, name):
    start = OxmlElement('w:bookmarkStart')
    start.set(qn('w:id'), str(identifier)); start.set(qn('w:name'), name)
    end = OxmlElement('w:bookmarkEnd'); end.set(qn('w:id'), str(identifier))
    paragraph._p.insert(1 if paragraph._p.pPr is not None else 0, start)
    paragraph._p.append(end)


def parse_blocks():
    lines = CONTENT.read_text(encoding='utf-8').splitlines()
    blocks = []
    i = 0
    while i < len(lines):
        line = lines[i].strip(); i += 1
        if not line:
            continue
        if line.startswith('## '):
            blocks.append(('h2', line[3:]))
        elif line.startswith('# '):
            blocks.append(('h1', line[2:]))
        elif line.startswith('::equation '):
            blocks.append(('equation', line.split()[1]))
        elif line.startswith('!['):
            match = re.fullmatch(r'!\[(.*?)\]\((.*?)\)', line)
            blocks.append(('image', match.groups()))
        elif line.startswith('|'):
            table = [line]
            while i < len(lines) and lines[i].strip().startswith('|'):
                table.append(lines[i].strip()); i += 1
            rows = []
            for entry in table:
                cells = [x.strip() for x in entry.strip('|').split('|')]
                if all(re.fullmatch(r'[:\- ]+', x) for x in cells):
                    continue
                rows.append(cells)
            blocks.append(('table', rows))
        elif line.startswith('- '):
            blocks.append(('bullet', line[2:]))
        else:
            while i < len(lines) and lines[i].strip() and not lines[i].startswith(('#', '![', '|', '- ', '::equation ')):
                line += ' ' + lines[i].strip(); i += 1
            blocks.append(('p', line))
    return blocks


def main(page_map=None):
    assert sha(TEMPLATE) == EXPECTED_TEMPLATE, 'Source template changed.'
    assert sha(ORIGINAL) == EXPECTED_PDF, 'Original NIR-2 changed.'
    source = Document(TEMPLATE)
    source_paragraphs = source.paragraphs
    patterns = {i: deepcopy(p._p) for i, p in enumerate(source_paragraphs)}
    task_table = deepcopy(source.tables[0]._tbl)
    document = Document(TEMPLATE)
    for element in list(document._element.body):
        if element.tag != qn('w:sectPr'):
            document._element.body.remove(element)

    def append_pattern(index, text=None):
        element = deepcopy(patterns[index]); strip_annotations(element)
        document._element.body.insert(len(document._element.body) - 1, element)
        p = Paragraph(element, document._body)
        if text is not None:
            text_in_pattern(p, text)
        return p

    # Preserve the existing title and administrative information without filling slots.
    baseline = Document(BASELINE)
    front = list(baseline._element.body)
    def element_text(e):
        return ''.join(t.text or '' for t in e.iter(qn('w:t')))
    toc_start = next(i for i,e in enumerate(front) if element_text(e) == 'СОДЕРЖАНИЕ')
    for element in front[:toc_start]:
        document._element.body.insert(len(document._element.body)-1,deepcopy(element))

    # Static, native linked TOC: populated from the rendered page map.
    toc_heading = append_pattern(38, 'СОДЕРЖАНИЕ')
    toc_heading.paragraph_format.page_break_before = True
    toc_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_heading.paragraph_format.keep_with_next = True
    blocks = parse_blocks()
    headings = [(kind, value) for kind, value in blocks if kind in {'h1', 'h2'}]
    toc_entries = [('Задания по практике для выполнения определенных видов работ, связанных с будущей профессиональной деятельностью (сбор и анализ данных и материалов, проведение исследований)', 'nir3_assignments')]
    heading_keys = {}
    for index, (kind, label) in enumerate(headings, 1):
        key = f'nir3_section_{index:02}'
        heading_keys[label] = key
        # Include every subsection now present, using the retained TOC pattern.
        toc_entries.append((label, key))
    for label, key in toc_entries:
        p = append_pattern(39, '')
        no_numbering(p)
        p.paragraph_format.keep_with_next = False
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.first_line_indent = Cm(0)
        if any(kind=='h2' and value==label for kind,value in headings):
            p.paragraph_format.left_indent=Cm(.5)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(16.5), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        hyperlink = OxmlElement('w:hyperlink'); hyperlink.set(qn('w:anchor'), key)
        for value in [label, '\t', str((page_map or {}).get(label, 0))]:
            r = OxmlElement('w:r')
            rpr = OxmlElement('w:rPr')
            fonts = OxmlElement('w:rFonts')
            for attr in ['ascii', 'hAnsi', 'cs']:
                fonts.set(qn('w:' + attr), 'Times New Roman')
            rpr.append(fonts)
            size = OxmlElement('w:sz'); size.set(qn('w:val'), '28'); rpr.append(size)
            r.append(rpr)
            if value == '\t':
                r.append(OxmlElement('w:tab'))
            else:
                t = OxmlElement('w:t'); t.text = value; r.append(t)
            hyperlink.append(r)
        p._p.append(hyperlink)

    # Preserve the entire existing assignment form and competency table.
    assignments_start = next(i for i,e in enumerate(front) if i > toc_start and element_text(e).startswith('МИНИСТЕРСТВО'))
    body_start = next(i for i,e in enumerate(front) if element_text(e) == 'ВВЕДЕНИЕ')
    for element in front[assignments_start:body_start]:
        document._element.body.insert(len(document._element.body)-1,deepcopy(element))
    # Keep the existing forms/table. The user's approved NIR-2 formatting takes
    # precedence over the generic STO-derived body geometry used previously.
    body_section=document.add_section(WD_SECTION_START.NEW_PAGE)
    body_section.right_margin=source.sections[0].right_margin
    body_section.different_first_page_header_footer=False
    heading_index = 0
    equation_index = 0
    for kind, value in blocks:
        if kind in {'h1', 'h2'}:
            heading_index += 1
            structural = value in {'ВВЕДЕНИЕ', 'ЗАКЛЮЧЕНИЕ', 'СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ'}
            p = append_pattern(77 if structural else (83 if kind == 'h1' else 90), value)
            no_numbering(p)
            ppr = p._p.get_or_add_pPr()
            for old in list(ppr.findall(qn('w:outlineLvl'))):
                ppr.remove(old)
            outline = OxmlElement('w:outlineLvl'); outline.set(qn('w:val'), '0' if kind == 'h1' else '1'); ppr.append(outline)
            p.paragraph_format.page_break_before = kind == 'h1' and value != 'ВВЕДЕНИЕ'
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(0 if kind == 'h1' else 6)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.first_line_indent = Cm(0 if structural else 1.25)
            p.paragraph_format.left_indent = Cm(0)
            p.paragraph_format.right_indent = Cm(0)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if structural else WD_ALIGN_PARAGRAPH.LEFT
            for run in p.runs:
                run.bold = False; run.font.size = Pt(14)
            bookmark(p, 1000 + heading_index, heading_keys[value])
        elif kind == 'equation':
            equation_index += 1
            p=append_pattern(78,'')
            p.paragraph_format.first_line_indent=Cm(0)
            p.paragraph_format.line_spacing=1.15
            p.paragraph_format.space_before=Pt(6)
            p.paragraph_format.space_after=Pt(6)
            p.paragraph_format.keep_with_next=True
            p.paragraph_format.tab_stops.add_tab_stop(Cm(8.05),WD_TAB_ALIGNMENT.CENTER)
            p.paragraph_format.tab_stops.add_tab_stop(Cm(16.5),WD_TAB_ALIGNMENT.RIGHT)
            p.alignment=WD_ALIGN_PARAGRAPH.LEFT
            p.add_run('\t')
            p._p.append(eq(value))
            p.add_run(f'\t({equation_index})')
            bookmark(p,3000+equation_index,f'equation_{equation_index}')
        elif kind in {'p', 'bullet'}:
            p = append_pattern(78 if kind == 'p' else 80, value if kind == 'p' else '– ' + value)
            no_numbering(p)
            p.paragraph_format.first_line_indent = Cm(1.25)
            if value.startswith('где '):p.paragraph_format.first_line_indent=Cm(0)
            p.paragraph_format.left_indent = Cm(0)
            p.paragraph_format.right_indent = Cm(0)
            p.paragraph_format.keep_with_next = value.startswith('Таблица ')
            if value.startswith('Таблица '):
                p.paragraph_format.first_line_indent = Cm(0)
            if re.match(r'^\d+\. ', value):
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.space_after = Pt(6)
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            for run in p.runs:
                run.bold = False
            p.paragraph_format.widow_control=True
        elif kind == 'image':
            caption, filename = value
            path = (CONTENT.parent / filename).resolve()
            p = append_pattern(78, '')
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing=1.0
            p.add_run().add_picture(str(path), width=Cm(16.3))
            cap = append_pattern(78, caption)
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap.paragraph_format.first_line_indent = Cm(0)
            cap.paragraph_format.keep_with_next = False
            cap.paragraph_format.space_after = Pt(6)
            cap.paragraph_format.line_spacing=1.0
            cap.paragraph_format.keep_together=True
            figure_number=int(re.match(r'Рисунок (\d+)',caption).group(1))
            bookmark(cap,2000+figure_number,f'figure_{figure_number}')
        elif kind == 'table':
            rows = value
            table = document.add_table(rows=len(rows), cols=len(rows[0]))
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.autofit = False
            col_widths = [3.7, 3.3, 4.1, 5.4] if len(rows[0]) == 4 else [4.2, 5.2, 7.1]
            if rows[0][0]=='Характеристика': col_widths=[6.5,5.,5.]
            for column, width in zip(table.columns, col_widths):
                column.width = Cm(width)
            borders = OxmlElement('w:tblBorders')
            for edge in ['top', 'left', 'bottom', 'right', 'insideH', 'insideV']:
                e = OxmlElement('w:' + edge); e.set(qn('w:val'), 'single'); e.set(qn('w:sz'), '4'); e.set(qn('w:color'), '000000'); borders.append(e)
            table._tbl.tblPr.append(borders)
            margins=OxmlElement('w:tblCellMar')
            for edge in ['top','bottom','left','right']:
                e=OxmlElement('w:'+edge);e.set(qn('w:w'),'35' if edge in {'top','bottom'} else '55');e.set(qn('w:type'),'dxa');margins.append(e)
            table._tbl.tblPr.append(margins)
            repeat = OxmlElement('w:tblHeader'); table.rows[0]._tr.get_or_add_trPr().append(repeat)
            for row_index,(row, row_values) in enumerate(zip(table.rows, rows)):
                row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
                for cell, text, cell_width in zip(row.cells, row_values, col_widths):
                    cell.width = Cm(cell_width)
                    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
                    p = cell.paragraphs[0]
                    p.style = source.styles['ПР_Абзац'].name
                    p.paragraph_format.first_line_indent = Cm(0)
                    p.paragraph_format.line_spacing = 1.0
                    p.paragraph_format.keep_with_next = False
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    run = p.add_run(text); run.font.name = 'Times New Roman'; run.font.size = Pt(12)
                    if row_index==0:
                        shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'F1F3F5');cell._tc.get_or_add_tcPr().append(shade)

    apply_approved_format(document, source)
    apply_title_and_cover(document, source)
    update = document.settings.element.find(qn('w:updateFields'))
    if update is None:
        update = OxmlElement('w:updateFields'); document.settings.element.append(update)
    update.set(qn('w:val'), 'true')
    document.core_properties.title = 'Отчет по НИР-3'
    document.core_properties.subject = THESIS_TITLE
    document.core_properties.author = baseline.core_properties.author
    document.core_properties.comments = ''
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document.save(OUTPUT)

    # Restore preserve-only package bytes; no global restyling of the template.
    preserve = ['word/styles.xml', 'word/numbering.xml', 'word/fontTable.xml', 'word/footer1.xml']
    with ZipFile(TEMPLATE) as z:
        preserve.extend(n for n in z.namelist() if n.startswith('word/theme/'))
        originals = {n: z.read(n) for n in preserve}
    with ZipFile(OUTPUT) as z:
        members = {n: z.read(n) for n in z.namelist()}
    members.update(originals)
    with ZipFile(OUTPUT, 'w', compression=ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
    with ZipFile(OUTPUT) as z:
        assert all(z.read(n) == data for n, data in originals.items())
        assert z.testzip() is None
    assert sha(TEMPLATE) == EXPECTED_TEMPLATE and sha(ORIGINAL) == EXPECTED_PDF
    mapping = ROOT / 'artifacts/report_revision/heading_keys.json'
    mapping.parent.mkdir(parents=True, exist_ok=True)
    mapping.write_text(json.dumps({'entries':toc_entries, 'heading_keys':heading_keys}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'output':str(OUTPUT), 'headings':len(headings), 'toc_entries':len(toc_entries),
                      'preserved_parts':preserve, 'originals_unchanged':True}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page-map', type=Path)
    args = parser.parse_args()
    main(json.loads(args.page_map.read_text(encoding='utf-8')) if args.page_map else None)
