"""Scientific invariants and integration checks; requires `reproduction setup`."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from scipy import stats

from reproduction import ALGORITHMS
from reproduction.analysis import mann_whitney,summary_table
from reproduction.benchmark import CEC2022,EvaluationBudget,BudgetExhausted,OPTIMA,checkpoints,error_value
from reproduction.experiments import job_seed,load_config,validate_config,run_job
from reproduction.native import BUILD
from reproduction.python_algorithms import indices,madde,apgsk_imode,archive_update,midpoint

@pytest.mark.parametrize('d',[10,20])
@pytest.mark.parametrize('f',range(1,13))
def test_official_optima_and_batch_parity(f,d):
    objective=CEC2022(f,d)
    x=np.loadtxt(BUILD/'input_data'/f'shift_data_{f}.txt').reshape(-1)[:d]
    assert objective(x)[0]==pytest.approx(OPTIMA[f-1],abs=1e-8)
    points=np.random.default_rng(f+d).uniform(-80,80,(3,d))
    batch=objective(points)
    singles=np.array([objective(point)[0] for point in points])
    np.testing.assert_allclose(batch,singles,rtol=1e-13,atol=1e-10)

def test_true_budget_partial_batch_and_target():
    class Sphere:
        dimension=10; optimum=0
        def __init__(self): self.calls=0
        def __call__(self,x): self.calls+=len(x); return np.sum(x*x,axis=1)
    sphere=Sphere(); evaluate=EvaluationBudget(sphere,9)
    evaluate(np.ones((4,10))); evaluate(np.zeros((3,10)))
    tail=evaluate(np.ones((10,10)))
    assert sphere.calls==evaluate.count==9
    assert np.isinf(tail[2:]).all()
    assert evaluate.first_hit==5
    assert len(evaluate.trace)==16
    assert evaluate.trace[-1][1:]==(9,0.0)
    with pytest.raises(BudgetExhausted): evaluate(np.zeros((1,10)))
    assert sphere.calls==9

def test_donor_constraints_and_archive_deduplication():
    rng=np.random.default_rng(42)
    for n in (4,12,100):
        r1,r2,r3=indices(rng,n,n+10); target=np.arange(n)
        assert np.all(r1!=target) and np.all(r2!=target) and np.all(r3!=target)
        assert np.all(r1!=r2) and np.all(r1!=r3) and np.all(r2!=r3)
    archive=np.array([[2.,2.],[1.,1.]])
    np.testing.assert_equal(archive_update(archive,np.empty((0,2)),10,rng),archive)
    assert len(archive_update(archive,np.array([[2.,2.]]),10,rng))==2
    assert len(archive_update(archive,np.array([[3.,3.]]),2,rng))==2

@pytest.mark.parametrize('algorithm',ALGORITHMS)
def test_deterministic_exact_budget_jobs(algorithm,tmp_path):
    def job(directory):
        return (algorithm,10,4,0,42,2347,str(directory),{},'test-identity')
    first=run_job(job(tmp_path/'first')); second=run_job(job(tmp_path/'second'))
    assert first['status']=='complete',first
    assert second['status']=='complete',second
    assert first['evaluations']==second['evaluations']==2347
    assert first['best_value']==second['best_value']
    assert first['artifact_sha256']==second['artifact_sha256']
    # Cached jobs require intact output artifacts.
    trace=tmp_path/'first/trace.csv'; trace.write_text('corrupted')
    with pytest.raises(ValueError,match='Corrupted'):
        run_job(job(tmp_path/'first'))

def test_mann_whitney_sign_ties_and_reference_scipy():
    def frame(errors):
        return pd.DataFrame({'error':errors,'budget':100,'first_hit':np.nan})
    a,b=frame([1,1,2,2,3]),frame([4,4,5,5,6])
    result=mann_whitney(a,b,False)
    assert result['z']>0
    expected=stats.mannwhitneyu(a.error,b.error,method='asymptotic',use_continuity=False).pvalue
    assert result['p']==pytest.approx(expected)
    tied=mann_whitney(frame([0]*30),frame([0]*30),False)
    assert tied['p']==1 and tied['z']==0
    fast=frame([0]*30); fast['first_hit']=10
    slow=frame([0]*30); slow['first_hit']=90
    assert mann_whitney(fast,slow,True)['outcome']==1
    assert mann_whitney(fast,slow,False)['outcome']==0

def test_config_seed_and_error_guards():
    config=load_config('configs/paper.json')
    assert config['runs']==30 and config['budgets']=={'10':200000,'20':1000000}
    assert job_seed(42,10,1,0)==job_seed(42,10,1,0)
    assert job_seed(42,10,1,0)!=job_seed(42,10,1,1)
    config['algorithms'].append('unimplemented')
    with pytest.raises(ValueError): validate_config(config)
    with pytest.raises(ValueError): error_value(1,300)
    np.testing.assert_equal(error_value(np.array([300,300+1e-9,301]),300),[0,0,1])

def test_paper_table_inconsistency_preserved():
    reference=pd.read_csv('reference/paper_lbc_results.csv')
    row=reference[(reference.dimension==10)&(reference.function==2)].iloc[0]
    assert row['worst']==0 and row['mean']>0

def test_mls_full_budget_bound_regression(tmp_path):
    job=('MLS-LSHADE',10,8,0,1568597544,200000,str(tmp_path/'repaired'),{},'bounds-regression')
    result=run_job(job)
    assert result['status']=='complete',result
    assert result['bound_repairs']>0
    assert result['evaluations']==200000
    raw=run_job(('MLS-LSHADE-source',*job[1:6],str(tmp_path/'source'),{},'bounds-regression'))
    assert raw['status']=='failed'
    assert 'out-of-bounds' in raw['error_message']
