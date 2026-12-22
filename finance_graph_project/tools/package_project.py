"""Verify preserved references and package portable sources, evidence and reports."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source-archive', type=Path)
parser.add_argument('--output', type=Path, default=root.parent / 'NIR3_Completed_Package.zip')
args = parser.parse_args()
integrity = {'references': [], 'all_references_identical': None}
if args.source_archive:
    integrity['source_archive_sha256'] = hashlib.sha256(args.source_archive.read_bytes()).hexdigest()
    with ZipFile(args.source_archive) as archive:
        for item in archive.infolist():
            if item.is_dir() or '/references/' not in item.filename:
                continue
            relative = item.filename.split('/', 1)[1]
            original = archive.read(item)
            current = (root / relative).read_bytes()
            equal = current == original
            integrity['references'].append(dict(path=relative, identical=equal,
                                               sha256=hashlib.sha256(current).hexdigest()))
    integrity['all_references_identical'] = all(r['identical'] for r in integrity['references'])
    if not integrity['references'] or not integrity['all_references_identical']:
        raise RuntimeError('Reference integrity verification failed.')
(root / 'artifacts/source-integrity.json').write_text(json.dumps(integrity, ensure_ascii=False, indent=2), encoding='utf-8')
excluded = {'.venv', '__pycache__', '.pytest_cache', '.git', '.cache', 'cache', 'tmp',
            'report_render', 'protocol_render', 'old_report_review', 'pass1', 'pass2', 'pass3', 'final_render', 'final_updated'}
files = []
for path in sorted(root.rglob('*')):
    relative = path.relative_to(root)
    if relative.parts[:2] == ('artifacts','title_revision') and relative.as_posix() not in {
        'artifacts/title_revision/before/NIR3_Report_Updated_RU_Approved_Format.docx',
        'artifacts/title_revision/document-check.json',
        'artifacts/title_revision/fidelity-check.json',
        'artifacts/title_revision/format-check.json',
        'artifacts/title_revision/visual-check.json'}:
        continue
    if relative.parts[:2] == ('artifacts','format_restore') and relative.as_posix() not in {
        'artifacts/format_restore/before/NIR3_Report_Updated_RU.docx',
        'artifacts/format_restore/document-check.json',
        'artifacts/format_restore/fidelity-check.json',
        'artifacts/format_restore/visual-check.json',
        'artifacts/format_restore/old-pdf-inspection.json'}:
        continue
    # Keep reproducible report inputs/evidence, omit large trial renders/profiles.
    if relative.parts[:2] == ('artifacts','report_polish') and path.name not in {
        'baseline_NIR3_Report_Updated_RU.docx','baseline_content.md','baseline.json',
        'document-check.json','visual-check.json','test-results.xml','temporal-evidence.json'}:
        continue
    if (path.is_file() and not excluded.intersection(relative.parts)
            and path.name not in {'superseded_materials.md','NIR3_Report_RU.pdf','NIR3_Report_RU.docx'}
            and path.resolve() != args.output.resolve() and path.suffix not in {'.pyc', '.db', '.sqlite'}):
        files.append(path)
with ZipFile(args.output, 'w', compression=ZIP_DEFLATED) as archive:
    for path in files:
        archive.write(path, 'finance_graph_project/' + path.relative_to(root).as_posix())
with ZipFile(args.output) as archive:
    if archive.testzip() is not None:
        raise RuntimeError('ZIP CRC verification failed.')
print(json.dumps({'files':len(files), 'bytes':args.output.stat().st_size,
                  'references_verified':len(integrity['references']),
                  'archive_sha256':hashlib.sha256(args.output.read_bytes()).hexdigest()}, indent=2))
