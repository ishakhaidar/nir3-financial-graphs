"""Extract local references without modifying the originals."""
from pathlib import Path
from zipfile import ZipFile
import json
from docx import Document
from pypdf import PdfReader

root = Path(__file__).resolve().parents[1]
out = root / 'docs' / 'reference_extracts'
out.mkdir(parents=True, exist_ok=True)
for path in sorted((root / 'references').rglob('*')):
    if path.suffix == '.docx':
        doc = Document(path)
        text = '\n'.join(p.text for p in doc.paragraphs)
        for i, table in enumerate(doc.tables, 1):
            text += f'\nTABLE {i}\n' + '\n'.join(' | '.join(c.text for c in r.cells) for r in table.rows)
        sec = doc.sections[0]
        meta = {'file': str(path.relative_to(root)), 'page_cm': [sec.page_width.cm, sec.page_height.cm],
                'margins_cm': [sec.top_margin.cm, sec.right_margin.cm, sec.bottom_margin.cm, sec.left_margin.cm]}
        text = json.dumps(meta, ensure_ascii=False) + '\n' + text
    elif path.suffix == '.pdf':
        pdf = PdfReader(path)
        text = '\n'.join(f'\nPAGE {i}\n{page.extract_text()}' for i, page in enumerate(pdf.pages, 1))
    elif path.suffix == '.zip':
        with ZipFile(path) as archive:
            text = '\n'.join(archive.namelist())
            for name in archive.namelist():
                if name.endswith(('.md', '.txt', '.py')):
                    text += '\nFILE ' + name + '\n' + archive.read(name).decode('utf-8', errors='replace')
    else:
        continue
    (out / (path.stem + '.txt')).write_text(text, encoding='utf-8')
    print(path.relative_to(root), len(text))
