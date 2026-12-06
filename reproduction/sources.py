"""Checksum-verified downloads of original research software and data."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import time
from urllib.request import urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXTERNAL = ROOT / 'external'
LBC = EXTERNAL / 'cec2022_full/2022-SO-BO-main/Codes_of_Top_ranked_Algorithm/NL-SHADE-LBC'
RSP = EXTERNAL / 'cec2021/Codes-of-top-methods/NL-SHADE-RSP/E-0125-code'
MLS = EXTERNAL / 'cec2021/Codes-of-top-methods/MLS_LSHADE-codes/codes/MLS-LSHADE'
APGSK = EXTERNAL / 'cec2021/APGSK_IMODE Code'
MADDE = EXTERNAL / 'cec2021/Codes-of-top-methods/MadDE-main/MadDE-main/MadDE'
BENCHMARK = EXTERNAL / 'benchmark/CEC2022/C-Code'

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def extract_zip(source, target):
    target = Path(target).resolve()
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source) as archive:
        for item in archive.infolist():
            path = (target / item.filename).resolve()
            if not path.is_relative_to(target):
                raise ValueError(f'Unsafe archive member: {item.filename}')
        archive.extractall(target)

def prepare_sources():
    """Fetch only pinned inputs; reject changed upstream content rather than drift."""
    lock = json.loads((ROOT / 'sources.lock.json').read_text(encoding='utf-8'))
    for name, record in lock.items():
        target = ROOT / 'downloads' / name
        target.parent.mkdir(exist_ok=True)
        if not target.exists():
            for attempt in range(4):
                try:
                    with urlopen(record['url'], timeout=120) as response:
                        payload = response.read()
                    if hashlib.sha256(payload).hexdigest() != record['sha256']:
                        raise ValueError(f'Checksum mismatch for {name}')
                    target.write_bytes(payload)
                    break
                except Exception:
                    if attempt == 3:
                        raise
                    time.sleep(attempt + 1)
        if sha256(target) != record['sha256']:
            raise ValueError(f'Checksum mismatch for {target}; do not use changed inputs')
    if not BENCHMARK.exists():
        extract_zip(ROOT / 'downloads/cec2022.zip', EXTERNAL / 'benchmark')
    if not LBC.exists():
        extract_zip(ROOT / 'downloads/cec2022_full.zip', EXTERNAL / 'cec2022_full')
    top = EXTERNAL / 'cec2021/Codes-of-top-methods'
    if not top.exists():
        extract_zip(ROOT / 'downloads/cec2021_top.zip', EXTERNAL / 'cec2021')
    for archive in top.glob('*.zip'):
        if not archive.with_suffix('').exists():
            extract_zip(archive, archive.with_suffix(''))
    if not MLS.exists():
        archive = top / 'MLS_LSHADE-codes/codes.zip'
        extract_zip(archive, archive.parent / 'codes')
    if not APGSK.exists():
        tar = shutil.which('tar')
        if tar:
            subprocess.run([tar, '-xf', str(top / 'APGSK_IMODE Code.rar'), '-C', str(EXTERNAL / 'cec2021')], check=True)
        else:
            raise RuntimeError('Unpack APGSK_IMODE Code.rar into external/cec2021 with a RAR-capable archive tool.')
    if not (APGSK / 'APGSK_IMODE.m').exists():
        raise RuntimeError('APGSK-IMODE reference archive was not unpacked successfully')
    print('Verified original sources and benchmark archives.')
    return lock
