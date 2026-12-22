"""Read rendered PDF headings to populate and verify the linked DOCX TOC."""
import argparse
import json
from pathlib import Path
import re
import unicodedata

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]


def normalized(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text))


def make_page_map(pdf):
    keys = json.loads((ROOT / 'artifacts/report_revision/heading_keys.json').read_text(encoding='utf-8'))
    pages = [normalized(p.extract_text()) for p in PdfReader(pdf).pages]
    # A complete TOC can span more than one page: find the real assignment form.
    first_assignment=next(i for i,page in enumerate(pages) if normalized('Направлен на практику приказом по университету') in page)
    result = {}
    for label, _ in keys['entries']:
        matches = [i+1 for i, page in enumerate(pages) if i >= first_assignment and normalized(label) in page]
        if not matches:
            raise RuntimeError(f'Heading not found in rendered PDF: {label}')
        result[label] = matches[0]
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/report_revision/page_map.json')
    args = parser.parse_args()
    result = make_page_map(args.pdf)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
