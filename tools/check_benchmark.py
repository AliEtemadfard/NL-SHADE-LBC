"""Cross-check official C++ against the separately distributed official Python code.

The Python reference is used only for validation; all experiment algorithms use
the C++ evaluator. Paths are adapted in memory, leaving the download unchanged.
"""
from pathlib import Path
import json
import sys
import types
import traceback
import contextlib
import io
import zipfile
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from reproduction.benchmark import CEC2022
from reproduction.sources import sha256

def main():
    expected=json.loads((ROOT/'sources.lock.json').read_text())['cec2022_python.zip']['sha256']
    archive_path=ROOT/'downloads/cec2022_python.zip'
    assert sha256(archive_path)==expected
    with zipfile.ZipFile(archive_path) as archive:
        source=archive.read('Python/CEC2022.py').decode('utf-8-sig')
    source=source.replace('input_data/',(ROOT/'build/input_data').as_posix()+'/')
    # C-Code's F8 shift file contains additional rows. The C++ evaluator reads
    # its first nx entries; adapt only the Python loader to do the same.
    source=source.replace('OShift_temp = np.loadtxt(FileName)',
        'OShift_temp = np.loadtxt(FileName)\n      if func_num < 9:\n        OShift_temp = OShift_temp.reshape(-1)')
    # Repair an unrelated bitwise/chained-comparison diagnostic, not a formula.
    source=source.replace('if (nx!=2|nx!=10|nx!=20):','if nx not in (2,10,20):')
    module=types.ModuleType('official_cec2022_reference')
    exec(compile(source,'official_CEC2022.py','exec'),module.__dict__)
    rows=[]
    rng=np.random.default_rng(20221201)
    for d in (10,20):
        for f in range(1,13):
            for point in range(3):
                x=rng.uniform(-80,80,d)
                native=float(CEC2022(f,d)(x)[0])
                try:
                    reference=float(module.cec22_test_func(x.copy(),d,1,f)[0])
                    ok=bool(np.isclose(native,reference,rtol=1e-10,atol=1e-7))
                    row=dict(dimension=d,function=f,point=point,native=native,reference=reference,matched=ok)
                except Exception as exc:
                    row=dict(dimension=d,function=f,point=point,native=native,matched=False,
                             reference_error=str(exc),traceback=traceback.format_exc())
                rows.append(row)
    out=ROOT/'results/validation'; out.mkdir(parents=True,exist_ok=True)
    (out/'benchmark_crosscheck_compatible.json').write_text(json.dumps(rows,indent=2)+'\n')
    (out/'benchmark_compatibility_notes.json').write_text(json.dumps({
        'unmodified_common_data_check':'66/72; F8 loader raises on extra rows in the C++ package shift file',
        'compatibility_patches':['Flatten non-composition shift data as C++ does',
                                  'Fix the Python reference dimensionality diagnostic condition'],
        'objective_formula_changes':False,'checks':len(rows),
        'matched':sum(row['matched'] for row in rows)},indent=2)+'\n')
    failures=[row for row in rows if not row['matched']]
    print(f'Official C++ / Python cross-check: {len(rows)-len(failures)}/{len(rows)} matched.')
    if failures:
        print(json.dumps(failures[:8],indent=2))
        raise SystemExit(1)

if __name__=='__main__':
    main()
