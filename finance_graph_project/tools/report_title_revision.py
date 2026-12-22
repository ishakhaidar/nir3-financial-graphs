"""User-authorised thesis title and NIR-2 cover data restoration.

Dates are copied from the supplied old report for subsequent manual editing;
they do not certify semester-3 practice/submission dates.
"""
from copy import deepcopy
from docx.oxml.ns import qn

OLD_THESIS_TITLE = 'Использование динамических графов для анализа взаимосвязей финансовых инструментов и оптимизации инвестиционного портфеля'
THESIS_TITLE = 'Исследование методов применения динамических графов для анализа взаимосвязей финансовых инструментов и оптимизации инвестиционного портфеля'


def apply_title_and_cover(document, source):
    paragraphs = list(document.paragraphs)
    # These source slots contain precisely the values printed in NIR-2.pdf;
    # no sample names, groups or supervisor fields are copied.
    for index in (9, 11, 14, 16, 28, 29):
        old = paragraphs[index]._p
        old.getparent().replace(old, deepcopy(source.paragraphs[index]._p))
    # The completed NIR-2 has no extra blank line before the supervisor and
    # before the date block. Remove only those two known cover placeholders.
    for index in (22, 27):
        old = paragraphs[index]._p
        assert not paragraphs[index].text.strip()
        old.getparent().remove(old)
    for paragraph in document.paragraphs:
        # Formal thesis title is a plain-text slot in the assignment form.
        # Retain paragraph and character properties and all other content.
        for node in paragraph._p.iter(qn('w:t')):
            if node.text and OLD_THESIS_TITLE in node.text:
                node.text = node.text.replace(OLD_THESIS_TITLE, THESIS_TITLE)
    document.core_properties.subject = THESIS_TITLE

