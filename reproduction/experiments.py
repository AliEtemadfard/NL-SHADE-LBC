"""Isolated, resumable experiment jobs with recorded protocol and code identity."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import time

import numpy as np
import pandas as pd

from . import ALGORITHMS
from .benchmark import CEC2022, EvaluationBudget, checkpoints, error_value
from .native import BUILD
from .sources import ROOT, sha256

def load_config(path):
    config=json.loads(Path(path).read_text(encoding='utf-8'))
    validate_config(config)
    return config

def validate_config(config):
    if not config['label'] or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in config['label']):
        raise ValueError('Label must be a simple directory name')
    if not set(config['algorithms']) <= set(ALGORITHMS)|{'NL-SHADE-LBC-paper-rank','MLS-LSHADE-source'}:
        raise ValueError('Unknown algorithm')
    if not config['algorithms'] or len(set(config['algorithms']))!=len(config['algorithms']):
        raise ValueError('Algorithms must be a nonempty unique list')
    if not config['functions'] or not set(config['functions'])<=set(range(1,13)) or len(set(config['functions']))!=len(config['functions']):
        raise ValueError('Functions must be a nonempty unique subset of F1-F12')
    if not config['dimensions'] or not set(config['dimensions'])<={10,20} or len(set(config['dimensions']))!=len(config['dimensions']):
        raise ValueError('Dimensions must be a nonempty unique subset of 10 and 20')
    if not isinstance(config['runs'],int) or not 1<=config['runs']<=10000:
        raise ValueError('Runs must be a positive integer')
    for d in config['dimensions']:
        b=config['budgets'][str(d)]
        if not isinstance(b,int) or b<max(2*d*d,30*d,int(75*d**(2/3))):
            raise ValueError('Budget must cover each algorithm initial population')
    if config.get('parameters'):
        allowed={'MadDE':{'population_factor','memory_factor','archive_ratio','p_best','q_crossover'},
                 'APGSK-IMODE':{'population_factor','cycle_length','archive_case_fix'}}
        for alg,values in config['parameters'].items():
            if alg not in allowed or not set(values)<=allowed[alg]:
                raise ValueError(f'Unsupported parameters for {alg}; native reference settings are fixed')

def protocol_identity(config):
    effective={k:v for k,v in config.items() if k not in ('workers','label')}
    effective['source_lock']=sha256(ROOT/'sources.lock.json')
    effective['implementation']={p.name:sha256(p) for p in (ROOT/'reproduction').glob('*.py')}
    effective['native_build']=json.loads((BUILD/'manifest.json').read_text())
    for name,digest in effective['native_build']['benchmark_data'].items():
        if sha256(BUILD/'input_data'/name)!=digest:
            raise ValueError(f'Benchmark data changed after build: {name}')
    effective['python']=platform.python_version()
    effective['numpy']=np.__version__
    payload=json.dumps(effective,sort_keys=True).encode()
    return hashlib.sha256(payload).hexdigest(),effective

def job_seed(base,dimension,function,run):
    # Same deterministic problem/run seed for each algorithm, independent of
    # scheduling. Different RNG implementations prevent paired random streams.
    return int(np.random.SeedSequence([base,dimension,function,run]).generate_state(1)[0])

def run_job(job):
    algorithm,d,f,run,seed,budget,out,parameters,identity=job
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    record_path=out/'result.json'
    if record_path.exists():
        record=json.loads(record_path.read_text())
        if record['identity']!=identity:
            raise ValueError('Saved job identity does not match the current protocol')
        if record['status']=='complete':
            for name in ('trace.csv','solution.csv'):
                if sha256(out/name)!=record['artifact_sha256'][name]:
                    raise ValueError(f'Corrupted saved artifact: {out/name}')
            return record
    trace_path=out/'trace.csv'; solution_path=out/'solution.csv'
    start=time.perf_counter()
    base=dict(algorithm=algorithm,dimension=d,function=f,run=run,seed=seed,budget=budget,identity=identity)
    try:
        if algorithm in ('MadDE','APGSK-IMODE'):
            from .python_algorithms import madde,apgsk_imode
            evaluate=EvaluationBudget(CEC2022(f,d),budget)
            method=madde if algorithm=='MadDE' else apgsk_imode
            method(evaluate,seed,parameters)
            pd.DataFrame(evaluate.trace,columns=['checkpoint','evaluations','best_value']).to_csv(trace_path,index=False)
            np.savetxt(solution_path,evaluate.best_x,fmt='%.17g')
            count=evaluate.count
            first_hit=evaluate.first_hit
            bound_repairs=0
        else:
            if parameters:
                raise ValueError('Original C++ settings are fixed; use a separately named variant for ablations')
            exe=BUILD/(algorithm+('.exe' if os.name=='nt' else ''))
            proc=subprocess.run([str(exe),str(d),str(f),str(budget),str(seed),str(trace_path),str(solution_path)],
                                text=True,capture_output=True,timeout=86400)
            (out/'native.log').write_text(proc.stdout+'\n'+proc.stderr,encoding='utf-8')
            if proc.returncode:
                raise RuntimeError(f'Native optimizer exited with {proc.returncode}: {proc.stderr.strip()}')
            count=budget
            match=re.search(r'target_evaluations=(-?\d+)',proc.stdout)
            if match is None:
                raise ValueError('Native optimizer did not report target attainment')
            first_hit=int(match.group(1)); first_hit=None if first_hit<0 else first_hit
            match=re.search(r'bound_repairs=(\d+)',proc.stdout)
            bound_repairs=int(match.group(1)) if match else 0
        trace=pd.read_csv(trace_path)
        if count!=budget or len(trace)!=16 or not np.array_equal(trace.evaluations,checkpoints(d,budget)):
            raise ValueError('Incorrect evaluation count or checkpoint trace')
        if not np.isfinite(trace.best_value).all() or np.any(np.diff(trace.best_value)>1e-8):
            raise ValueError('Nonfinite or nonmonotone best-so-far trace')
        x=np.loadtxt(solution_path)
        actual=float(CEC2022(f,d)(x)[0])
        best=float(trace.best_value.iloc[-1])
        if not np.isclose(actual,best,rtol=1e-11,atol=1e-8):
            raise ValueError('Saved solution does not reproduce the saved objective')
        optimum=float(CEC2022(f,d).optimum)
        result={**base,'status':'complete','evaluations':count,'best_value':best,
                'error':float(error_value(best,optimum)),
                'first_hit':first_hit,
                'bound_repairs':bound_repairs,
                'elapsed_seconds':time.perf_counter()-start,
                'artifact_sha256':{name:sha256(out/name) for name in ('trace.csv','solution.csv')}}
    except Exception as exc:
        result={**base,'status':'failed','elapsed_seconds':time.perf_counter()-start,'error_message':str(exc)}
    temp=record_path.with_suffix('.tmp')
    temp.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8'); temp.replace(record_path)
    return result

def run_experiment(config,output_root=None,workers=None):
    validate_config(config)
    root=Path(output_root or ROOT/'results'/config['label']).resolve()
    root.mkdir(parents=True,exist_ok=True)
    identity,effective=protocol_identity(config)
    manifest=root/'manifest.json'
    if manifest.exists():
        saved=json.loads(manifest.read_text())
        if saved['identity']!=identity:
            raise ValueError('This directory contains a different protocol/code build. Choose a new label or output directory.')
    else:
        manifest.write_text(json.dumps({'identity':identity,'config':config,'effective':effective,
                                       'created_at':datetime.now(timezone.utc).isoformat(),
                                       'platform':platform.platform()},indent=2)+'\n',encoding='utf-8')
    jobs=[]
    for d in config['dimensions']:
        for f in config['functions']:
            for run in range(config['runs']):
                seed=job_seed(config['base_seed'],d,f,run)
                for algorithm in config['algorithms']:
                    out=root/'raw'/algorithm/f'D{d}'/f'F{f:02d}'/f'run_{run:03d}'
                    jobs.append((algorithm,d,f,run,seed,config['budgets'][str(d)],str(out),
                                 config.get('parameters',{}).get(algorithm,{}),identity))
    count_workers=int(workers or config.get('workers',1))
    if count_workers<1:
        raise ValueError('Workers must be positive')
    records=[]
    print(f'{config["label"]}: {len(jobs)} jobs; {sum(j[5] for j in jobs):,} objective evaluations; {count_workers} workers',flush=True)
    with ProcessPoolExecutor(max_workers=count_workers) as pool:
        futures={pool.submit(run_job,job):job for job in jobs}
        for future in as_completed(futures):
            result=future.result(); records.append(result)
            print(f'[{len(records)}/{len(jobs)}] {result["algorithm"]} D{result["dimension"]} F{result["function"]} run {result["run"]}: {result["status"]}',flush=True)
    frame=pd.DataFrame(records).sort_values(['dimension','function','algorithm','run'])
    frame.to_csv(root/'runs.csv',index=False)
    failed=frame.status.ne('complete').sum()
    print(f'Completed {len(frame)-failed}/{len(frame)} jobs. Outputs: {root}',flush=True)
    return frame
