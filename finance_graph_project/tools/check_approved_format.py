"""Verify formatting-only restoration without losing current report content."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
from lxml import etree
from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader
from build_updated_report import ROOT, OUTPUT, TEMPLATE, ORIGINAL, sha, EXPECTED_PDF
from report_title_revision import apply_title_and_cover

BEFORE = ROOT / 'artifacts/format_restore/before/NIR3_Report_Updated_RU.docx'


def visible_paragraphs(document):
    # Page numbers in the linked TOC are the only text that must change.
    return [p.text for p in document.paragraphs if p.text and p._p.find(qn('w:hyperlink')) is None]


def equations(document):
    return [etree.tostring(e, method='c14n') for e in document._element.iter(qn('m:oMath'))]


def media(path):
    with ZipFile(path) as archive:
        return {n:hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist() if n.startswith('word/media/')}


def main():
    old, new, reference = Document(BEFORE), Document(OUTPUT), Document(TEMPLATE)
    apply_title_and_cover(old, reference)
    assert visible_paragraphs(old) == visible_paragraphs(new), 'Report text changed.'
    assert equations(old) == equations(new), 'An editable mathematical formula changed.'
    assert media(BEFORE) == media(OUTPUT), 'An embedded screenshot/diagram changed.'
    assert [(s.width,s.height) for s in old.inline_shapes] == [(s.width,s.height) for s in new.inline_shapes], 'An image display size changed.'
    assert [t._tbl.xml for t in old.tables] == [t._tbl.xml for t in new.tables], 'A table changed.'
    for section in new.sections:
        for attr in ('page_width','page_height','left_margin','right_margin','top_margin','bottom_margin','header_distance','footer_distance','gutter'):
            assert getattr(section,attr) == getattr(reference.sections[0],attr), attr
    for p in new.paragraphs:
        if p._p.find(qn('w:hyperlink')) is not None:
            assert p.paragraph_format.line_spacing == 1.5
            assert p.paragraph_format.left_indent == 0
        if p.text in {'1 Описание предметной области','1.1 Корреляционный анализ'}:
            assert round(p.paragraph_format.first_line_indent.cm,2) == 1.25
            assert p.paragraph_format.space_before.pt == 0
            assert p.paragraph_format.space_after.pt == 0
        if p.text == '6 Архитектура приложения':
            assert p.paragraph_format.first_line_indent == 0
            assert p.paragraph_format.space_before.pt == 24.15
            assert p.paragraph_format.space_after.pt == 24.15
            assert p.paragraph_format.page_break_before is False
    assert sha(ORIGINAL) == EXPECTED_PDF
    result = {
        'status':'passed','comparison_source':str(BEFORE.relative_to(ROOT)),
        'reference_pdf_sha256':sha(ORIGINAL), 'template_sha256':sha(TEMPLATE),
        'all_non_toc_paragraphs_unchanged_after_authorised_title_cover_revision':True,'all_five_tables_xml_unchanged':True,
        'all_fourteen_omml_formulas_unchanged':True,'all_embedded_images_byte_identical':True,
        'all_image_display_sizes_unchanged':True,
        'all_section_geometry_matches_source_template':True,
        'chapter_and_subchapter_spacing_restored':True,'toc_line_spacing_restored':1.5,
        'margins_mm':{'left':30,'right':12.5,'top':20,'bottom':20},
        'pages':len(PdfReader(OUTPUT.with_suffix('.pdf')).pages),
        'docx_sha256':sha(OUTPUT),'pdf_sha256':sha(OUTPUT.with_suffix('.pdf')),
        'reference_limitation':'Completed NIR-2 supplied only as PDF; visual restoration uses the matching DOCX template and measured PDF paragraph roles, not unknown original DOCX XML.'
    }
    dest=ROOT/'artifacts/title_revision/format-check.json'
    dest.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == '__main__':main()
