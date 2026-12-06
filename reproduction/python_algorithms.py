"""NumPy ports of the released MadDE and APGSK-IMODE MATLAB implementations.

Sources: P-N-Suganthan/2021-SO-BCO, Codes-of-top-methods (1).zip.
See docs/PROVENANCE.md for attribution, preserved source quirks, and differences.
These are source-based ports, not a claim of MATLAB bitwise equivalence.
"""
from __future__ import annotations

import numpy as np


def rounded(x):
    """MATLAB/C++ rounding of positive population sizes (not banker's rounding)."""
    return int(np.floor(x+0.5))

def midpoint(mutant, parent):
    return np.where(mutant < -100,(-100+parent)/2,np.where(mutant > 100,(100+parent)/2,mutant))

def indices(rng,n,union):
    r0 = np.arange(n)
    r1 = rng.integers(n,size=n)
    bad = r1==r0
    while bad.any():
        r1[bad]=rng.integers(n,size=bad.sum()); bad=r1==r0
    r2 = rng.integers(union,size=n)
    bad=(r2==r0)|(r2==r1)
    while bad.any():
        r2[bad]=rng.integers(union,size=bad.sum()); bad=(r2==r0)|(r2==r1)
    r3 = rng.integers(n,size=n)
    bad=(r3==r0)|(r3==r1)|(r3==r2)
    while bad.any():
        r3[bad]=rng.integers(n,size=bad.sum()); bad=(r3==r0)|(r3==r1)|(r3==r2)
    return r1,r2,r3

def parameters(rng,mf,mc,n):
    memory = rng.integers(len(mf),size=n)
    f = mf[memory]+0.1*rng.standard_cauchy(n)
    bad=f<=0
    while bad.any():
        f[bad]=mf[memory[bad]]+0.1*rng.standard_cauchy(bad.sum()); bad=f<=0
    cr=np.clip(rng.normal(mc[memory],0.1),0,1)
    cr[mc[memory]==-1]=0
    return np.minimum(f,1),cr

def update_memory(mf,mc,pos,f,cr,improvement,no_success):
    good=improvement>0
    if good.any():
        w=improvement[good]/improvement[good].sum()
        fs,cs=f[good],cr[good]
        mf[pos]=np.sum(w*fs**2)/np.sum(w*fs)
        mc[pos]=-1 if cs.max()==0 or mc[pos]==-1 else np.sum(w*cs**2)/np.sum(w*cs)
        return (pos+1)%len(mf)
    mf[pos]=mc[pos]=no_success
    return pos

def update_probabilities(operators,improvement,fitness):
    relative=improvement/np.maximum(np.abs(fitness),np.finfo(float).tiny)
    means=np.array([relative[operators==i].mean() if np.any(operators==i) else 0 for i in range(3)])
    # MATLAB's all-elements condition `if count_S~=0` requires all three
    # operators to improve; retain that condition rather than silently tune it.
    return np.clip(means/means.sum(),0.1,0.9) if np.all(means>0) else np.full(3,1/3)

def archive_update(archive,parents,capacity,rng):
    archive=np.concatenate((archive,parents))
    # Both original updateArchive.m implementations remove duplicate rows.
    _,unique_indices=np.unique(archive,axis=0,return_index=True)
    if len(unique_indices)<len(archive):
        archive=archive[unique_indices]
    if len(archive)>capacity:
        archive=archive[rng.permutation(len(archive))[:capacity]]
    return archive

def binomial(rng,mutant,parent,cr):
    n,d=parent.shape
    mask=rng.random((n,d))<=cr[:,None]
    mask[np.arange(n),rng.integers(d,size=n)]=True
    return np.where(mask,mutant,parent)

def madde(evaluate,seed,settings=None):
    """CEC 2021 SUBHO-selected MadDE settings retained for the 2022 paper."""
    settings=settings or {}
    d=evaluate.dimension
    rng=np.random.Generator(np.random.MT19937(seed))
    nmax=int(settings.get('population_factor',2)*d*d)
    h=int(settings.get('memory_factor',10)*d)
    arc=float(settings.get('archive_ratio',2.3))
    p=float(settings.get('p_best',0.18))
    qcr=float(settings.get('q_crossover',0.01))
    pop=rng.uniform(-100,100,(nmax,d))
    fitness=evaluate(pop)
    archive=np.empty((0,d)); mf=np.full(h,0.2); mc=np.full(h,0.2); pos=0
    probabilities=np.full(3,1/3)
    while evaluate.remaining:
        n=len(pop)
        oldpop=pop.copy()
        order=np.argsort(fitness,kind='stable'); pop=pop[order]; fitness=fitness[order]
        f,cr=parameters(rng,mf,mc,n)
        union=np.concatenate((pop,archive))
        r1,r2,r3=indices(rng,n,len(union))
        # Source uses thresholds from clipped probabilities without renormalizing.
        draws=rng.random(n)
        op=np.where(draws<=probabilities[0],0,np.where(draws<=probabilities[:2].sum(),1,2))
        best=pop[rng.integers(max(rounded(p*n),2),size=n)]
        qrate=2*p-p*evaluate.count/evaluate.budget
        qbest=pop[rng.integers(max(rounded(qrate*n),2),size=n)]
        attraction=0.5+0.5*evaluate.count/evaluate.budget
        mutant=pop+f[:,None]*(best-pop+pop[r1]-union[r2])
        mutant[op==1]=(pop+f[:,None]*(pop[r1]-union[r2]))[op==1]
        mutant[op==2]=(f[:,None]*(pop[r1]+attraction*(qbest-pop[r3])))[op==2]
        mutant=midpoint(mutant,pop)
        qn=max(rounded(qrate*len(union)),2)
        qparent=union[rng.integers(qn,size=len(union))][:n]
        parent=pop.copy(); use=rng.random(n)<=qcr; parent[use]=qparent[use]
        trial=binomial(rng,mutant,parent,cr)
        child=evaluate(trial)
        improvement=np.maximum(0,fitness-child)
        good=improvement>0
        # Preserve the released MadDE source's unsorted popold archive insertion.
        archive=archive_update(archive,oldpop[good],rounded(arc*n),rng)
        probabilities=update_probabilities(op,improvement,fitness)
        pos=update_memory(mf,mc,pos,f,cr,improvement,0.5)
        pop[good]=trial[good]; fitness[good]=child[good]
        target=max(4,rounded((4-nmax)*evaluate.count/evaluate.budget+nmax))
        if target<n:
            keep=np.argsort(fitness,kind='stable')[:target]
            pop=pop[keep]; fitness=fitness[keep]
            if len(archive)>rounded(arc*target):
                archive=archive[rng.permutation(len(archive))[:rounded(arc*target)]]

class IMODE:
    def __init__(self,d,rng,initial_population,archive_case_fix=False):
        self.rng=rng
        self.mf=np.full(15*d,0.5); self.mc=np.full(15*d,0.5); self.pos=0
        self.archive=np.empty((0,d)); self.capacity=rounded(1.4*initial_population)
        self.probabilities=np.full(3,1/3)
        self.archive_case_fix=archive_case_fix

    def step(self,pop,fitness,evaluate):
        rng=self.rng; n,d=pop.shape
        f,cr=parameters(rng,self.mf,self.mc,n)
        order=np.argsort(fitness,kind='stable'); pop=pop[order].copy(); fitness=fitness[order].copy()
        cr=np.sort(cr)
        union=np.concatenate((pop,self.archive))
        r1,r2,r3=indices(rng,n,len(union))
        draws=rng.random(n)
        op=np.where(draws<=self.probabilities[0],0,np.where(draws<=self.probabilities[:2].sum(),1,2))
        best=pop[rng.integers(max(rounded(0.25*n),1),size=n)]
        mutant=pop+f[:,None]*(best-pop+pop[r1]-union[r2])
        mutant[op==1]=(pop+f[:,None]*(best-pop+pop[r1]-pop[r3]))[op==1]
        best=pop[rng.integers(max(rounded(0.5*n),2),size=n)]
        mutant[op==2]=(f[:,None]*(pop[r1]+best-pop[r3]))[op==2]
        # han_boun.m overrides the passed hb with a uniform draw from 1,2,3.
        bound=int(rng.integers(1,4))
        if bound==1:
            mutant=midpoint(mutant,pop)
        elif bound==2:
            # Retain source behavior: the formula references the lower bound
            # in both branches and the parent rather than the mutant.
            mutant=np.where((mutant < -100)|(mutant > 100),np.clip(-200-pop,-100,100),mutant)
        else:
            low=mutant < -100; mutant[low]=rng.uniform(-100,100)
            high=mutant > 100; mutant[high]=rng.uniform(-100,100)
        if rng.random()<0.3:
            trial=binomial(rng,mutant,pop,cr)
        else:
            # Original exponential crossover ends at the last coordinate;
            # it does not wrap around to the first coordinate.
            trial=pop.copy()
            for i in range(n):
                start=int(rng.integers(d)); end=start
                while rng.random()<cr[i] and end<d-1:
                    end+=1
                trial[i,start:end+1]=mutant[i,start:end+1]
        child=evaluate(trial)
        improvement=np.maximum(0,fitness-child); good=improvement>0
        new_archive=archive_update(self.archive,pop[good],self.capacity,rng)
        # Released MATLAB writes archive.Pop but reads archive.pop. Preserve
        # that empty active archive by default; expose the fix as an ablation.
        if self.archive_case_fix:
            self.archive=new_archive
        self.probabilities=update_probabilities(op,improvement,fitness)
        self.pos=update_memory(self.mf,self.mc,self.pos,f,cr,improvement,0.2)
        pop[good]=trial[good]; fitness[good]=child[good]
        order=np.argsort(fitness,kind='stable')
        return pop[order],fitness[order]

class APGSK:
    def __init__(self,rng):
        self.rng=rng
        self.weights=np.array([0.85,0.05,0.05,0.05])
        self.improvements=np.zeros(4)

    def step(self,pop,fitness,evaluate):
        rng=self.rng; n,d=pop.shape
        progress=evaluate.count/evaluate.budget
        if progress<0.1:
            self.weights=np.array([0.85,0.05,0.05,0.05])
        else:
            self.weights=0.95*self.weights+0.05*self.improvements
            self.weights/=self.weights.sum()
        op=np.searchsorted(np.cumsum(self.weights),rng.random(n),side='left')
        kf=np.array([0.1,1.0,0.5,1.0])[op]
        kr=np.array([0.2,0.1,0.9,0.9])[op]
        if progress>=0.1 and not (rng.random()>=0.1 and progress>0.5):
            kf=np.full(n,-0.1)
        exponent=0.5 if rng.random()>progress else 2
        junior_d=rounded(d*(1-progress)**exponent)
        order=np.argsort(fitness,kind='stable')
        rank=np.argsort(order)
        left=order[np.maximum(rank-1,0)]; right=order[np.minimum(rank+1,n-1)]
        left[order[0]]=order[1]; right[order[0]]=order[2]
        left[order[-1]]=order[-3]; right[order[-1]]=order[-2]
        r3=rng.integers(n,size=n)
        bad=(r3==np.arange(n))|(r3==left)|(r3==right)
        while bad.any():
            r3[bad]=rng.integers(n,size=bad.sum()); bad=(r3==np.arange(n))|(r3==left)|(r3==right)
        sign=np.where(fitness>fitness[r3],1,-1)
        junior=pop+kf[:,None]*(pop[left]-pop[right]+sign[:,None]*(pop[r3]-pop))
        top=rounded(n*0.1); bottom=rounded(n*0.9)
        a=order[rng.integers(top,size=n)]
        b=order[rng.integers(top,bottom,size=n)]
        c=order[rng.integers(bottom,n,size=n)]
        better=fitness>fitness[b]
        senior=pop+kf[:,None]*(pop[a]-pop[b]+pop-pop[c])
        senior[better]=(pop+kf[:,None]*(pop[a]-pop+pop[b]-pop[c]))[better]
        junior=midpoint(junior,pop); senior=midpoint(senior,pop)
        jmask=rng.random((n,d))<=junior_d/d
        smask=(~jmask)&(rng.random((n,d))<=kr[:,None])
        jmask &= rng.random((n,d))<=kr[:,None]
        trial=pop.copy(); trial[jmask]=junior[jmask]; trial[smask]=senior[smask]
        child=evaluate(trial)
        improvement=np.maximum(0,fitness-child); good=improvement>0
        score=np.array([improvement[op==i].sum() for i in range(4)])
        if score.sum()>0:
            score/=score.sum(); best=int(score.argmax())
            other=np.arange(4)!=best; score[other]=np.maximum(score[other],0.05)
            score[best]=1-score[other].sum()
        else:
            score[:]=0.25
        self.improvements=score
        pop=pop.copy(); fitness=fitness.copy(); pop[good]=trial[good]; fitness[good]=child[good]
        return pop,fitness

def apgsk_imode(evaluate,seed,settings=None):
    """Released 30D hybrid with the 75:25 split and 50-generation cycles."""
    settings=settings or {}; d=evaluate.dimension
    rng=np.random.Generator(np.random.MT19937(seed))
    nmax=int(settings.get('population_factor',30)*d)
    if nmax%4:
        raise ValueError('APGSK-IMODE population size must be divisible by 4')
    cycle_length=int(settings.get('cycle_length',50))
    pop=rng.uniform(-100,100,(nmax,d)); fitness=evaluate(pop)
    n2=nmax//4; n1=nmax-n2
    p1,p2=pop[:n1].copy(),pop[n1:].copy(); f1,f2=fitness[:n1].copy(),fitness[n1:].copy()
    imode=IMODE(d,rng,n1,bool(settings.get('archive_case_fix',False))); apgsk=APGSK(rng)
    cycle=0; probabilities=np.ones(2); winner=0
    while evaluate.remaining:
        cycle+=1
        if cycle==cycle_length+1:
            quality=np.array([f1.min(),f2.min()]); norm=1-quality/quality.sum()
            probabilities=np.clip(norm/norm.sum(),0.1,0.9)
            winner=int(probabilities.argmax())
            if probabilities[0]!=probabilities[1]:
                probabilities[:]=0; probabilities[winner]=1
        elif cycle==2*cycle_length:
            # Preserve the source's sharing positions. IMODE sorts its own
            # population; APGSK's first row need not be its best solution.
            if winner==0:
                p2[-1]=p1[0]; f2[-1]=f1[0]
                order=np.argsort(f2,kind='stable'); p2=p2[order]; f2=f2[order]
            else:
                p1[-1]=p2[0]; f1[-1]=f2[0]
                order=np.argsort(f1,kind='stable'); p1=p1[order]; f1=f1[order]
            cycle=1; probabilities[:]=1
        if rng.random()<=probabilities[0]:
            p1,f1=imode.step(p1,f1,evaluate)
            target=max(4,rounded((4-n1)*evaluate.count/evaluate.budget+n1))
            if len(p1)>target:
                order=np.argsort(f1,kind='stable')[:target]; p1=p1[order]; f1=f1[order]
                # Source updates the capacity scalar but does not trim here.
                imode.capacity=target
        if evaluate.remaining and rng.random()<probabilities[1]:
            p2,f2=apgsk.step(p2,f2,evaluate)
            target=max(12,rounded((12-n2)*evaluate.count/evaluate.budget+n2))
            if len(p2)>target:
                order=np.argsort(f2,kind='stable')[:target]; p2=p2[order]; f2=f2[order]
        # The source has a target-based early stop. Full-budget comparison
        # intentionally continues so every method receives the same budget.
