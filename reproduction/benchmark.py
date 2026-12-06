"""Official CEC 2022 C++ evaluation through ctypes, with exact FE accounting."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import numpy as np

from .native import BUILD

OPTIMA = np.array([300,400,600,800,900,1800,2000,2200,2300,2400,2600,2700],dtype=float)
FUNCTIONS = ('Zakharov','Rosenbrock','Schaffer F7','Noncontinuous Rastrigin','Levy',
             'Hybrid 1','Hybrid 2','Hybrid 3','Composition 1','Composition 2','Composition 3','Composition 4')

def checkpoints(dimension, budget):
    values = np.maximum(1, np.floor(dimension**(np.arange(16)/5-3)*budget)).astype(int)
    values[-1] = budget
    return values

def error_value(value, optimum, tolerance=1e-8):
    value = np.asarray(value)-optimum
    # A significantly negative value indicates an evaluator/data mismatch.
    if np.any(value < -1e-7):
        raise ValueError('Objective below the documented optimum; benchmark validation required')
    return np.where(value <= tolerance, 0.0, value)

class CEC2022:
    """The official native evaluator is process-global and not thread-safe.

    Worker processes are isolated. Serial calls across functions and dimensions
    use the upstream reinitialization logic. Do not call concurrently in threads.
    """
    _library = None

    def __init__(self, function, dimension):
        if function not in range(1,13) or dimension not in (10,20):
            raise ValueError('CEC 2022 reproduction supports F1-F12 and dimensions 10 or 20')
        self.function, self.dimension = int(function), int(dimension)
        self.optimum = OPTIMA[function-1]
        if CEC2022._library is None:
            path = BUILD / ('cec2022.dll' if os.name=='nt' else 'cec2022.so')
            if not path.exists():
                raise RuntimeError('Native benchmark not built. Run: python -m reproduction setup')
            library = ctypes.CDLL(str(path))
            ptr = ctypes.POINTER(ctypes.c_double)
            library.evaluate.argtypes = [ptr,ptr,ctypes.c_int,ctypes.c_int,ctypes.c_int]
            library.evaluate.restype = None
            CEC2022._library = library
        self.evaluate_native = CEC2022._library.evaluate

    def __call__(self, candidates):
        array = np.ascontiguousarray(np.atleast_2d(candidates),dtype=np.float64)
        if array.shape[1]!=self.dimension or not np.isfinite(array).all():
            raise ValueError('Invalid candidate shape or nonfinite coordinate')
        if np.any(np.abs(array)>100.00000001):
            raise ValueError('Candidate outside [-100, 100]')
        result = np.empty(len(array),dtype=np.float64)
        ptr = ctypes.POINTER(ctypes.c_double)
        self.evaluate_native(array.ctypes.data_as(ptr),result.ctypes.data_as(ptr),self.dimension,len(array),self.function)
        if not np.isfinite(result).all():
            raise ValueError('Native benchmark returned nonfinite objective values')
        return result

class BudgetExhausted(Exception):
    pass

class EvaluationBudget:
    def __init__(self, objective, budget):
        if budget < 1:
            raise ValueError('Budget must be positive')
        self.objective, self.budget = objective, int(budget)
        self.dimension = objective.dimension
        self.count = 0
        self.best = float('inf')
        self.best_x = None
        self.checkpoints = checkpoints(self.dimension,self.budget)
        self.trace = []
        self.first_hit = None

    @property
    def remaining(self):
        return self.budget-self.count

    def __call__(self, x):
        if self.remaining == 0:
            raise BudgetExhausted()
        x = np.atleast_2d(x)
        n = min(len(x),self.remaining)
        values = self.objective(x[:n])
        running = np.minimum.accumulate(np.minimum(values,self.best))
        start = self.count
        if self.first_hit is None:
            hits=np.flatnonzero(running-self.objective.optimum<=1e-8)
            if len(hits):
                self.first_hit=int(start+hits[0]+1)
        while len(self.trace)<16 and self.checkpoints[len(self.trace)] <= start+n:
            fe = self.checkpoints[len(self.trace)]
            self.trace.append((len(self.trace),int(fe),float(running[fe-start-1])))
        i = int(values.argmin())
        if values[i]<self.best:
            self.best = float(values[i]); self.best_x = x[i].copy()
        self.count += n
        # Unevaluated trial candidates cannot enter selection at a partial end.
        out = np.full(len(x),np.inf)
        out[:n] = values
        return out
