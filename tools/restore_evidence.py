"""Restore the published evidence snapshot without overwriting existing files."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT=Path(__file__).resolve().parents[1]

def main():
    manifest=ROOT/'artifacts/evidence_manifest.json'
    if not manifest.exists():
        print('No packaged evidence snapshot is present; new results remain available normally.')
        return
    info=json.loads(manifest.read_text())
    archive_path=ROOT/'artifacts'/info['archive']
    if hashlib.sha256(archive_path.read_bytes()).hexdigest()!=info['sha256']:
        raise ValueError('Evidence archive checksum mismatch')
    destination=(ROOT/'results/published').resolve()
    with zipfile.ZipFile(archive_path) as archive:
        for item in archive.infolist():
            target=(destination/item.filename).resolve()
            if not target.is_relative_to(destination):
                raise ValueError('Evidence archive member outside destination')
            if item.is_dir():
                target.mkdir(parents=True,exist_ok=True)
            elif not target.exists():
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(archive.read(item))
    print('Saved evidence is available under results/published/.')

if __name__=='__main__':
    main()
