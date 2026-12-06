"""Summaries, paper-reference comparisons, unpaired tests, and convergence plots."""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

from .benchmark import OPTIMA,error_value
from .sources import ROOT

def load_runs(root):
    root=Path(root)
    records=[json.loads(p.read_text()) for p in (root/'raw').rglob('result.json')]
    return pd.DataFrame(records)

def summary_table(frame):
    good=frame[frame.status=='complete']
    return good.groupby(['dimension','function','algorithm'],as_index=False).agg(
        runs=('error','size'),best=('error','min'),worst=('error','max'),median=('error','median'),
        mean=('error','mean'),std=('error',lambda x:np.std(x,ddof=0)),
        success_rate=('error',lambda x:np.mean(x==0)),mean_seconds=('elapsed_seconds','mean'))

def mann_whitney(reference,other,speed_ties=True):
    """Positive z means lower errors for the reference. Tie-corrected normal U.

    At the target, speed_ties orders otherwise equal zero errors using first-hit
    FEs. The paper does not fully specify its tie-break procedure, so both modes
    are exported, not presented as an exact reconstruction of Tables I/III/IV.
    """
    combined=pd.concat([reference,other],ignore_index=True)
    error=combined.error.to_numpy()
    speed=combined.first_hit.fillna(combined.budget).to_numpy() if 'first_hit' in combined else combined.budget.to_numpy()
    tuples=[(e,s if speed_ties and e==0 else 0) for e,s in zip(error,speed)]
    ordering={value:i for i,value in enumerate(sorted(set(tuples)))}
    ranks=np.array([ordering[value] for value in tuples])
    n,m=len(reference),len(other)
    a,b=ranks[:n],ranks[n:]
    u=stats.mannwhitneyu(a,b,alternative='two-sided',method='asymptotic',use_continuity=False).statistic
    _,ties=np.unique(ranks,return_counts=True)
    total=n+m
    variance=n*m/12*((total+1)-np.sum(ties**3-ties)/(total*(total-1)))
    z=(n*m/2-u)/np.sqrt(variance) if variance>0 else 0.0
    p=2*stats.norm.sf(abs(z))
    return dict(u=float(u),z=float(z),p=float(p),outcome=int(np.sign(z)) if p<0.01 else 0)

def pairwise_tests(frame,speed_ties=True):
    rows=[]
    good=frame[frame.status=='complete']
    for (d,f),group in good.groupby(['dimension','function']):
        reference=group[group.algorithm=='NL-SHADE-LBC']
        if len(reference)<2:
            continue
        for alg,other in group.groupby('algorithm'):
            if alg=='NL-SHADE-LBC' or len(other)<2:
                continue
            if set(other.run)!=set(reference.run):
                continue
            rows.append(dict(dimension=d,function=f,algorithm=alg,n_reference=len(reference),
                             n_other=len(other),speed_ties=speed_ties,**mann_whitney(reference,other,speed_ties)))
    return pd.DataFrame(rows)

def friedman_summary(frame):
    """Standard Friedman: one block per function, mean final error per method.

    Export conventional 1-based ranks and a clearly labeled zero-based rank sum.
    The latter is a diagnostic only, not the paper's unspecified ranking code.
    """
    out=[]; tests=[]
    for d,group in frame[frame.status=='complete'].groupby('dimension'):
        table=group.groupby(['function','algorithm']).error.mean().unstack()
        table=table.dropna()
        if table.shape[0]<2 or table.shape[1]<3:
            continue
        ranks=table.rank(axis=1,method='average')
        for alg in table.columns:
            out.append(dict(dimension=d,algorithm=alg,functions=len(table),
                            mean_rank=float(ranks[alg].mean()),rank_sum_zero_based=float((ranks[alg]-1).sum())))
        values=stats.friedmanchisquare(*(table[col].values for col in table.columns))
        tests.append(dict(dimension=int(d),functions=len(table),algorithms=list(table.columns),
                          statistic=float(values.statistic),p=float(values.pvalue)))
    return pd.DataFrame(out),tests

def paper_comparison(summary):
    reference=pd.read_csv(ROOT/'reference/paper_lbc_results.csv')
    lbc=summary[summary.algorithm=='NL-SHADE-LBC']
    merged=lbc.merge(reference,on=['dimension','function'],suffixes=('_observed','_paper'))
    if merged.empty:
        return merged
    merged['mean_difference']=merged.mean_observed-merged.mean_paper
    merged['mean_ratio']=np.where(merged.mean_paper>0,merged.mean_observed/merged.mean_paper,np.nan)
    merged['paper_table_warning']=np.where((merged.dimension==10)&(merged.function==2),
        'Table VI reports worst=0 but positive mean/std; internally inconsistent','')
    return merged

def convergence_figure(root,dimension):
    import matplotlib.pyplot as plt
    root=Path(root)
    manifest=json.loads((root/'manifest.json').read_text())
    config=manifest['config']; funcs=config['functions']
    fig,axes=plt.subplots(int(np.ceil(len(funcs)/3)),3,figsize=(15,3.8*np.ceil(len(funcs)/3)),squeeze=False)
    for ax,f in zip(axes.flat,funcs):
        for alg in config['algorithms']:
            traces=[]
            for record in (root/'raw'/alg/f'D{dimension}'/f'F{f:02d}').glob('run_*/result.json'):
                if json.loads(record.read_text())['status']!='complete':
                    continue
                trace=pd.read_csv(record.parent/'trace.csv')
                traces.append(error_value(trace.best_value,OPTIMA[f-1]))
                x=trace.evaluations.to_numpy()
            if traces:
                values=np.array(traces)
                ax.plot(x,np.maximum(np.mean(values,axis=0),1e-8),label=alg)
                if len(values)>1:
                    low,high=np.quantile(values,[0.25,0.75],axis=0)
                    ax.fill_between(x,np.maximum(low,1e-8),np.maximum(high,1e-8),alpha=0.1)
        ax.set(xscale='log',yscale='log',title=f'F{f} - {dimension}D',xlabel='Function evaluations',ylabel='Error (floor 1e-8)')
        ax.grid(True,which='both',alpha=0.2)
    for ax in list(axes.flat)[len(funcs):]:
        ax.set_visible(False)
    handles,labels=axes.flat[0].get_legend_handles_labels()
    if handles:
        fig.legend(handles,labels,loc='lower center',ncol=3,frameon=False)
    fig.suptitle(f'{config["label"]}: mean convergence; shading = interquartile range')
    fig.tight_layout(rect=(0,0.07,1,0.96))
    return fig

def analyze(root):
    root=Path(root); frame=load_runs(root)
    if frame.empty:
        raise ValueError('No saved runs found')
    derived=root/'analysis'; derived.mkdir(exist_ok=True)
    summary=summary_table(frame); summary.to_csv(derived/'summary.csv',index=False)
    pairwise=pairwise_tests(frame,True); pairwise.to_csv(derived/'mann_whitney_speed_ties.csv',index=False)
    pairwise_tests(frame,False).to_csv(derived/'mann_whitney_error_only.csv',index=False)
    if not pairwise.empty:
        counts=pairwise.groupby(['dimension','algorithm']).outcome.agg(
            wins=lambda x:int((x==1).sum()),ties=lambda x:int((x==0).sum()),losses=lambda x:int((x==-1).sum()))
        counts.to_csv(derived/'wins_ties_losses.csv')
    ranks,tests=friedman_summary(frame); ranks.to_csv(derived/'friedman_ranks.csv',index=False)
    (derived/'friedman_tests.json').write_text(json.dumps(tests,indent=2,allow_nan=True)+'\n')
    comparison=paper_comparison(summary); comparison.to_csv(derived/'paper_comparison.csv',index=False)
    import matplotlib.pyplot as plt
    for d in sorted(frame.dimension.unique()):
        fig=convergence_figure(root,int(d)); fig.savefig(derived/f'convergence_D{d}.png',dpi=150); plt.close(fig)
    manifest=json.loads((root/'manifest.json').read_text()); config=manifest['config']
    expected=len(config['algorithms'])*len(config['dimensions'])*len(config['functions'])*config['runs']
    complete=int(frame.status.eq('complete').sum())
    paper_sized=(set(config['algorithms'])==set(__import__('reproduction').ALGORITHMS) and
                 set(config['dimensions'])=={10,20} and set(config['functions'])==set(range(1,13)) and
                 config['runs']==30 and config['budgets']=={'10':200000,'20':1000000} and not config.get('parameters'))
    status={'expected_jobs':expected,'completed_jobs':complete,'failed_jobs':int(frame.status.eq('failed').sum()),
            'paper_sized_protocol':paper_sized,'full_protocol_completed':paper_sized and complete==expected,
            'replication_claim':'No automatic validation claim. Review evaluator checks, source differences, and statistical results.'}
    lbc=frame[(frame.status=='complete')&(frame.algorithm=='NL-SHADE-LBC')]
    status['lbc_30_run_protocol_completed']=bool(
        len(lbc)==720 and lbc.groupby(['dimension','function']).size().eq(30).all() and
        set(lbc.dimension)=={10,20} and set(lbc.function)==set(range(1,13)) and
        lbc.apply(lambda row:row.budget=={10:200000,20:1000000}[row.dimension],axis=1).all() and
        not config.get('parameters'))
    (derived/'status.json').write_text(json.dumps(status,indent=2)+'\n')
    return dict(runs=frame,summary=summary,pairwise=pairwise,ranks=ranks,paper_comparison=comparison,status=status)
