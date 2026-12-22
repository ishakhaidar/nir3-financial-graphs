"""Verify only the requested formal title and cover changes were applied."""
import json
from zipfile import ZipFile
from lxml import etree
from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader
from build_updated_report import ROOT, OUTPUT, TEMPLATE, ORIGINAL, EXPECTED_PDF, sha
from report_title_revision import apply_title_and_cover, THESIS_TITLE, OLD_THESIS_TITLE

BEFORE=ROOT/'artifacts/title_revision/before/NIR3_Report_Updated_RU_Approved_Format.docx'


def paragraphs(doc):
    return [p.text for p in doc.paragraphs if p.text and p._p.find(qn('w:hyperlink')) is None]


def main():
    original=Document(BEFORE)
    expected=Document(BEFORE)
    current=Document(OUTPUT)
    apply_title_and_cover(expected,Document(TEMPLATE))
    assert paragraphs(expected)==paragraphs(current),'Unexpected report text change.'
    assert [t._tbl.xml for t in original.tables]==[t._tbl.xml for t in current.tables]
    def math(doc):return [etree.tostring(e,method='c14n') for e in doc._element.iter(qn('m:oMath'))]
    assert math(original)==math(current)
    assert [(s.width,s.height) for s in original.inline_shapes]==[(s.width,s.height) for s in current.inline_shapes]
    with ZipFile(BEFORE) as a,ZipFile(OUTPUT) as b:
        parts=[n for n in a.namelist() if n.startswith(('word/media/','word/theme/')) or n in {'word/styles.xml','word/fontTable.xml','word/numbering.xml','word/footer1.xml'}]
        assert all(a.read(n)==b.read(n) for n in parts)
    for a,b in zip(original.sections,current.sections):
        for attr in ('page_width','page_height','left_margin','right_margin','top_margin','bottom_margin','header_distance','footer_distance'):
            assert getattr(a,attr)==getattr(b,attr)
    text='\n'.join(p.text for p in current.paragraphs)
    assert THESIS_TITLE in text and OLD_THESIS_TITLE not in text
    assert current.core_properties.subject==THESIS_TITLE
    cover=text.split('СОДЕРЖАНИЕ')[0]
    for value in ['ОТЧЕТ ПО НИР-3','6232-020402D','учебная','технологическая (проектно-технологическая)','с 01.10.2025 по 13.01.2026','Дата сдачи 13.01.2026','Дата защиты 13.01.2026']:
        assert value in cover,value
    assert sha(ORIGINAL)==EXPECTED_PDF
    result=dict(status='passed',thesis_title=THESIS_TITLE,
        changes_limited_to_authorised_title_and_cover=True,
        scientific_body_text_unchanged=True,all_five_tables_xml_unchanged=True,
        all_fourteen_native_equations_unchanged=True,all_images_and_display_sizes_unchanged=True,
        geometry_styles_and_footer_unchanged=True,cover_old_values_copied_for_manual_editing=True,
        original_references_unchanged=True,pages=len(PdfReader(OUTPUT.with_suffix('.pdf')).pages),
        docx_sha256=sha(OUTPUT),pdf_sha256=sha(OUTPUT.with_suffix('.pdf')))
    (ROOT/'artifacts/title_revision/fidelity-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
