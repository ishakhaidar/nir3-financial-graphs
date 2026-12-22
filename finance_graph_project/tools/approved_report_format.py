"""Apply the student's supervisor-approved NIR-2 typography to current content.

The completed NIR-2 is PDF-only. Geometry is retained from its matching source
DOCX; paragraph roles are measured against the completed PDF, not generic STO
defaults. New figures and editable equations retain their readable object layout.
"""
import re
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

# Consecutive body baselines in the completed PDF are 24.00--24.27 pt. This is
# Word's 1.5 line spacing for 14 pt Times New Roman; a blank line is ~24.15 pt.
BLANK_LINE_PT = 24.15


def apply_approved_format(document, source):
    reference = source.sections[0]
    for section in document.sections:
        for attr in ('page_width', 'page_height', 'left_margin', 'right_margin',
                     'top_margin', 'bottom_margin', 'header_distance',
                     'footer_distance', 'gutter'):
            setattr(section, attr, getattr(reference, attr))

    body = False
    in_toc = False
    chapter = None
    structural = None
    for p in document.paragraphs:
        text = p.text.strip()
        if text == 'СОДЕРЖАНИЕ':
            in_toc = True
            continue
        if in_toc and p._p.find(qn('w:hyperlink')) is not None:
            fmt = p.paragraph_format
            fmt.line_spacing = 1.5
            fmt.space_before = Pt(0)
            fmt.space_after = Pt(0)
            fmt.left_indent = Cm(0)
            fmt.first_line_indent = Cm(0)
            fmt.tab_stops.clear_all()
            fmt.tab_stops.add_tab_stop(Cm(16.75), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
            continue
        if text.startswith('МИНИСТЕРСТВО'):
            in_toc = False
        if text == 'ВВЕДЕНИЕ':
            body = True
        if not body:
            continue

        fmt = p.paragraph_format
        ppr = p._p.pPr
        level = ppr.find(qn('w:outlineLvl')) if ppr is not None else None
        if level is not None:
            structural = text if text in {'ВВЕДЕНИЕ', 'ЗАКЛЮЧЕНИЕ', 'СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ'} else None
            main = re.match(r'^(\d+) ', text)
            if main:
                chapter = int(main.group(1))
            fmt.line_spacing = 1.5
            fmt.left_indent = Cm(0)
            fmt.right_indent = Cm(0)
            fmt.first_line_indent = Cm(0 if structural or main and chapter >= 4 else 1.25)
            fmt.space_before = Pt(BLANK_LINE_PT if main and 4 <= chapter <= 8 else 0)
            fmt.space_after = Pt(BLANK_LINE_PT if structural == 'ЗАКЛЮЧЕНИЕ' or main and chapter >= 4 else 0)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if structural else WD_ALIGN_PARAGRAPH.LEFT
            if text in {'10.2 Ограничения интерпретации', '11.4 Последовательность исследования'}:
                # These new sections have no old-page counterpart. Start their
                # complete blocks together instead of leaving a short trailing
                # paragraph on an otherwise empty page before the next chapter.
                fmt.page_break_before = True
            for run in p.runs:
                run.font.name = 'Times New Roman'
                run.font.size = Pt(14)
                run.bold = False
            if main and chapter in {5, 6, 7, 8}:
                # The completed report also allows a numbered chapter to follow
                # prose (chapter 4 on its page 12). Apply that flow where the
                # expanded NIR-3 text would otherwise leave a two-line page.
                # Type, indents and one-line heading gaps remain unchanged.
                fmt.page_break_before = False
            elif main and 4 <= chapter <= 8:
                # Word/LO suppress space-before at a forced page boundary. The
                # completed PDF instead has one actual blank body line here.
                blank = p.insert_paragraph_before('')
                blank.style = source.styles['ПР_Абзац'].name
                bf = blank.paragraph_format
                bf.page_break_before = True
                bf.line_spacing = 1.5
                bf.space_before = Pt(0)
                bf.space_after = Pt(0)
                bf.first_line_indent = Cm(0)
                bf.keep_with_next = True
                blank.add_run('').font.size = Pt(14)
                fmt.page_break_before = False
                fmt.space_before = Pt(0)
            continue

        # New mathematical/illustrative components have no equivalent in the old
        # report. Keep native OMML, size, spacing and image-caption attachment.
        if list(p._p.iter(qn('w:drawing'))) or list(p._p.iter(qn('m:oMath'))):
            continue
        if not text or text.startswith('Рисунок '):
            continue
        fmt.line_spacing = 1.5
        fmt.space_before = Pt(0)
        fmt.left_indent = Cm(0)
        fmt.right_indent = Cm(0)
        bullet = text.startswith('– ')
        indented = structural in {'ВВЕДЕНИЕ', 'СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ'} or structural is None and chapter in {1, 2, 3, 4, 7}
        fmt.first_line_indent = Cm(1.25 if indented else 0)
        late = structural == 'ЗАКЛЮЧЕНИЕ' or structural is None and chapter is not None and chapter >= 4
        fmt.space_after = Pt(BLANK_LINE_PT if late and not bullet else 0)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if text.startswith(('где ', 'Таблица ')):
            fmt.first_line_indent = Cm(0)
        if text.startswith('Таблица '):
            fmt.space_after = Pt(0)
        for run in p.runs:
            run.font.name = 'Times New Roman'
            run.font.size = Pt(14)
            run.bold = False

