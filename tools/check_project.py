"""Validate deliverable language, notebook structure, and packaged evidence integrity."""
from pathlib import Path, PurePosixPath
import ast
import hashlib
import json
import re
import zipfile
import nbformat

ROOT=Path(__file__).resolve().parents[1]

def main():
    paths=[ROOT/'README.md',ROOT/'sources.lock.json',ROOT/'Reproduce_NL_SHADE_LBC.ipynb']
    for folder,pattern in (('reproduction','*.py'),('tools','*.py'),('tests','*.py'),
                           ('configs','*.json'),('docs','*.md'),('reference','*.csv'),('reference','*.json')):
        paths.extend((ROOT/folder).glob(pattern))
    forbidden=re.compile(r'[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]')
    for path in paths:
        text=path.read_text(encoding='utf-8')
        if forbidden.search(text):
            raise ValueError(f'Unexpected non-English script in {path.relative_to(ROOT)}')
        if path.suffix=='.py':
            ast.parse(text,filename=str(path))
    notebook=nbformat.read(ROOT/'Reproduce_NL_SHADE_LBC.ipynb',as_version=4)
    nbformat.validate(notebook)
    for cell in notebook.cells:
        if cell.cell_type=='code':
            ast.parse(cell.source)
            assert cell.execution_count is not None,'Notebook has an unexecuted code cell'
            assert all(out.output_type!='error' for out in cell.outputs),'Notebook contains an error output'
    evidence=json.loads((ROOT/'artifacts/evidence_manifest.json').read_text())
    archive_path=ROOT/'artifacts'/evidence['archive']
    assert hashlib.sha256(archive_path.read_bytes()).hexdigest()==evidence['sha256']
    jobs=0
    with zipfile.ZipFile(archive_path) as archive:
        for name in archive.namelist():
            if '/raw/' not in name or not name.endswith('/result.json'):
                continue
            record=json.loads(archive.read(name))
            assert record['status']=='complete',name
            parent=PurePosixPath(name).parent
            for artifact,digest in record['artifact_sha256'].items():
                assert hashlib.sha256(archive.read(str(parent/artifact))).hexdigest()==digest,(name,artifact)
            jobs+=1
    assert jobs==936,f'Expected 720 target + 144 full-budget check + 72 pilot jobs, found {jobs}'
    print(f'Checked {len(paths)} English text/code artifacts, the executed notebook, and {jobs} packaged runs with intact traces/solutions.')

if __name__=='__main__':
    main()
