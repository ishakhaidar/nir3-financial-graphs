"""Structural and pagination checks for the updated source-derived report."""
from pathlib import Path
import json
import re
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader
from pypdf.generic import ContentStream

from build_updated_report import ROOT, TEMPLATE, ORIGINAL, OUTPUT, BASELINE, sha, EXPECTED_TEMPLATE, EXPECTED_PDF
from map_report_pages import make_page_map, normalized
from report_title_revision import apply_title_and_cover, THESIS_TITLE


if __name__ == '__main__':
    pdf = OUTPUT.with_suffix('.pdf')
    document = Document(OUTPUT)
    texts = list(document._element.iter(qn('w:t')))
    text = '\n'.join(node.text or '' for node in texts)
    forbidden = ['Иванов', 'Петров', 'ЭТО ПРИМЕРЫ', 'ПО ВСЕМ ПУНКТАМ', '6131-020402D',
                 '6132-020402D', '472-ПР', 'МАТЕРИАЛЫ ОТЧЁТА']
    assert not [item for item in forbidden if item in text], 'Old sample/admin content survived.'
    baseline=Document(BASELINE)
    # The latest request explicitly restores cover dates/types from NIR-2 and
    # changes the formal thesis title; all remaining administrative slots stay.
    apply_title_and_cover(baseline, Document(TEMPLATE))
    assert document.core_properties.subject == THESIS_TITLE
    assert THESIS_TITLE in text
    def element_text(e):return ''.join(t.text or '' for t in e.iter(qn('w:t')))
    old=list(baseline._element.body);new=list(document._element.body)
    old_toc=next(i for i,e in enumerate(old) if element_text(e)=='СОДЕРЖАНИЕ')
    new_toc=next(i for i,e in enumerate(new) if element_text(e)=='СОДЕРЖАНИЕ')
    assert [e.xml for e in old[:old_toc]]==[e.xml for e in new[:new_toc]],'Title/admin fields changed.'
    old_start=next(i for i,e in enumerate(old) if i>old_toc and element_text(e).startswith('МИНИСТЕРСТВО'))
    new_start=next(i for i,e in enumerate(new) if i>new_toc and element_text(e).startswith('МИНИСТЕРСТВО'))
    old_end=next(i for i,e in enumerate(old) if element_text(e)=='ВВЕДЕНИЕ')
    expected=old[old_start:old_end]
    assert [e.xml for e in expected]==[e.xml for e in new[new_start:new_start+len(expected)]], 'Assignment/admin form changed.'
    assert baseline.tables[0]._tbl.xml==document.tables[0]._tbl.xml,'Competency table changed.'
    assert document.core_properties.author==baseline.core_properties.author
    assert len(document.inline_shapes) == 14
    assert len(document.tables) == 5
    assert len(document.sections) == 2
    assert round(document.sections[0].right_margin.cm,2)==1.25
    assert round(document.sections[1].right_margin.cm,2)==1.25
    equations=list(document._element.iter(qn('m:oMath')))
    assert len(equations)==14
    captions=[int(re.match(r'Рисунок (\d+)',p.text).group(1)) for p in document.paragraphs if p.text.startswith('Рисунок ')]
    assert captions==list(range(1,15))
    body_tables=[int(re.match(r'Таблица (\d+)',p.text).group(1)) for p in document.paragraphs if p.text.startswith('Таблица ')]
    assert body_tables==[1,2,3,4]
    for p in document.paragraphs:
        if p.text.startswith('Рисунок '):
            assert list(p._p.getprevious().iter(qn('w:drawing'))),'Detached figure caption.'
    assert sha(TEMPLATE) == EXPECTED_TEMPLATE and sha(ORIGINAL) == EXPECTED_PDF
    preserve = ['word/styles.xml','word/numbering.xml','word/fontTable.xml','word/footer1.xml','word/theme/theme1.xml']
    with ZipFile(TEMPLATE) as old, ZipFile(OUTPUT) as new:
        assert all(old.read(name) == new.read(name) for name in preserve)
        assert new.testzip() is None
    bookmarks = {node.get(qn('w:name')) for node in document._element.iter(qn('w:bookmarkStart'))}
    links = list(document._element.iter(qn('w:hyperlink')))
    assert len(links) == 33
    assert all(link.get(qn('w:anchor')) in bookmarks for link in links)
    actual_pages = make_page_map(pdf)
    stored_pages = json.loads((ROOT / 'artifacts/report_revision/page_map.json').read_text(encoding='utf-8'))
    assert actual_pages == stored_pages
    label_keys = json.loads((ROOT / 'artifacts/report_revision/heading_keys.json').read_text(encoding='utf-8'))['entries']
    for (label, key), link in zip(label_keys, links):
        values = [node.text for node in link.iter(qn('w:t'))]
        assert values[0] == label and int(values[-1]) == actual_pages[label]
    reader=PdfReader(pdf)
    pages = reader.pages
    sparse = [(i+1, len(p.extract_text())) for i,p in enumerate(pages) if i > 1 and len(p.extract_text()) < 220
              and not any(op==b'Do' for _,op in ContentStream(p.get_contents(),reader).operations)]
    assert not sparse, f'Nearly empty pages: {sparse}'
    # Each source-authoritative heading must be present in the rendered body.
    rendered = normalized('\n'.join(page.extract_text() for page in pages))
    for paragraph in document.paragraphs:
        if paragraph._p.pPr is not None and paragraph._p.pPr.find(qn('w:outlineLvl')) is not None:
            assert normalized(paragraph.text) in rendered
    colored=[]
    for i,page in enumerate(pages):
        stack=[]
        for values,op in ContentStream(page.get_contents(),reader).operations:
            if op in {b'BDC',b'BMC'}:stack.append((bool(stack) and stack[-1]) or str(values[0])=='/Formula')
            elif op==b'EMC':
                if stack:stack.pop()
            elif stack and stack[-1] and op in {b'rg',b'RG',b'g',b'G'}:
                if any(float(v)!=0 for v in values):colored.append(i+1)
    assert not colored, f'Colored/missing-glyph formula placeholders on pages: {colored}'
    bibliography=text.split('СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ')[-1]
    assert re.findall(r'(?m)^([0-9]+)\. ',bibliography)==[str(i) for i in range(1,11)]
    body=text.rsplit('СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ',1)[0]
    references=set(int(v) for group in re.findall(r'\[([0-9, ]+)\]',body) for v in group.split(','))
    assert references==set(range(1,11))
    result = dict(status='passed', pages=len(pages), editable_images=len(document.inline_shapes),
                  native_tables=len(document.tables), linked_toc_entries=len(links),
                  native_equations=len(equations),
                  personal_fields_unchanged=True,
                  cover_values_restored_from_nir2_by_user_request=True,
                  remaining_admin_fields_unchanged=True,thesis_title=THESIS_TITLE,
                  competency_table_xml_unchanged=True,preserved_package_parts=preserve,
                  originals_unchanged=True, sample_text_removed=True,
                  toc_page_numbers_verified=True, nearly_empty_pages=sparse,
                  docx_sha256=sha(OUTPUT), pdf_sha256=sha(pdf))
    (ROOT / 'artifacts/title_revision/document-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
