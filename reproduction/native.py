"""Build adapters around the original C++ optimizers, not replacement algorithms.

Each native job runs in its own process. This isolates upstream global state and
leaks. The evaluator counts actual calls, records exact checkpoints, and throws
at the budget boundary, including evaluations inside MLS-LSHADE local search.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from .sources import ROOT, BENCHMARK, LBC, RSP, MLS, sha256

BUILD = ROOT / 'build'
HEADERS = '\n'.join('#include <'+x+'>' for x in (
    'algorithm','array','cmath','cstdio','cstdlib','cstring','fstream','iomanip',
    'iostream','limits','random','sstream','string','vector','ctime','exception','stdexcept'))+'\n'

def compiler():
    override = os.environ.get('CXX')
    if override:
        return [override]
    for name in ('g++', 'clang++'):
        path = shutil.which(name)
        if path:
            return [path]
    candidates = [ROOT / '.tools/ziglang/zig.exe', ROOT / '.tools/ziglang/zig']
    try:
        import ziglang
        candidates += [Path(ziglang.__path__[0]) / ('zig.exe' if os.name == 'nt' else 'zig')]
    except ImportError:
        pass
    for path in candidates:
        if path.exists():
            return [str(path), 'c++']
    raise RuntimeError('Install g++/clang++, set CXX, or run: python -m pip install --target .tools ziglang==0.15.2')

def replace_function(text, signature, body):
    start = text.index(signature)
    brace = text.index('{', start)
    level = 1
    end = brace+1
    while level:
        level += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[:brace] + '{\n' + body + '\n}' + text[end:]

def benchmark_source():
    source = (BENCHMARK / 'cec22_test_func.cpp').read_text(encoding='utf-8', errors='replace')
    source = re.sub(r'#include\s*<WINDOWS\.H>', '', source, flags=re.I)
    # Embed the data directory; Python and worker processes need no chdir.
    source = source.replace('input_data/', (BUILD / 'input_data').as_posix()+'/')
    source = source.replace('input_data\\\\', (BUILD / 'input_data').as_posix()+'/')
    return source

HOOK = r'''
struct BudgetExhausted {};
static int observed_n = 0, observed_budget = 0, observed_dim = 0;
static int observed_func = 0, observed_checkpoint = 0;
static int observed_target_fe = -1;
static int observed_bound_repairs = 0;
static double observed_best = std::numeric_limits<double>::infinity();
static std::vector<double> observed_x;
static std::ofstream observed_trace;
static int checkpoints[16];
static double offsets[12] = {300,400,600,800,900,1800,2000,2200,2300,2400,2600,2700};
static double observed_eval(double* x) {
    if (observed_n >= observed_budget) throw BudgetExhausted();
    for(int j=0;j<observed_dim;++j)
        if(!std::isfinite(x[j]) || x[j] < -100.00000001 || x[j] > 100.00000001)
            throw std::runtime_error("Nonfinite or out-of-bounds candidate from upstream optimizer");
    double value;
    cec22_test_func(x, &value, observed_dim, 1, observed_func);
    if(!std::isfinite(value)) throw std::runtime_error("Nonfinite CEC objective");
    ++observed_n;
    if(value < observed_best) {
        observed_best = value;
        observed_x.assign(x, x+observed_dim);
    }
    if(observed_target_fe < 0 && observed_best-offsets[observed_func-1] <= 1e-8) observed_target_fe=observed_n;
    while(observed_checkpoint < 16 && observed_n >= checkpoints[observed_checkpoint]) {
        observed_trace << observed_checkpoint << "," << observed_n << "," << std::setprecision(17) << observed_best << "\n";
        ++observed_checkpoint;
    }
    return value;
}
static void observed_start(int argc, char** argv) {
    if(argc != 7) throw std::runtime_error("Expected: DIM FUNCTION BUDGET SEED TRACE SOLUTION");
    observed_dim=std::stoi(argv[1]); observed_func=std::stoi(argv[2]); observed_budget=std::stoi(argv[3]);
    observed_trace.open(argv[5]);
    if(!observed_trace) throw std::runtime_error("Cannot open trace output");
    observed_trace << "checkpoint,evaluations,best_value\n";
    for(int k=0;k<16;++k) checkpoints[k]=std::max(1,int(std::floor(std::pow(double(observed_dim),k/5.0-3.0)*observed_budget)));
    checkpoints[15]=observed_budget;
}
static void observed_finish(char** argv) {
    // MLS-LSHADE may terminate using an inaccurate internal FE counter. Finish
    // with an explicit failure rather than pretend that unused budget was run.
    if(observed_n != observed_budget) throw std::runtime_error("Upstream optimizer stopped before the actual evaluation budget");
    std::ofstream sol(argv[6]);
    for(double x: observed_x) sol << std::setprecision(17) << x << "\n";
    std::cout << "evaluations=" << observed_n << " best=" << std::setprecision(17) << observed_best << " target_evaluations=" << observed_target_fe << " bound_repairs=" << observed_bound_repairs << std::endl;
}
'''

def make_shade(name):
    if name.startswith('NL-SHADE-LBC'):
        source = (LBC / 'nl_shade_lbc.cpp').read_text(encoding='utf-8')
        signature = 'double cec_22_(double* HostVector,int func_num)'
        initialize = 'opt.Initialize(GNVars*23,GNVars,observed_func,0,20*GNVars,1.0);'
        optimum = 'fopt = offsets[observed_func-1];'
        if name.endswith('paper-rank'):
            old = 'exp(-double(i)/(double)NInds)'
            assert source.count(old) == 1
            source = source.replace(old, 'exp(-4.0*double(i)/(double)NInds)')
    elif name == 'NL-SHADE-RSP':
        source = (RSP / 'nl_shade_rsp.cpp').read_text(encoding='utf-8')
        signature = 'double cec_21_(double* HostVector,int func_num,int bench_num)'
        initialize = 'opt.Initialize(GNVars*30,GNVars,observed_func,0,7,20*GNVars,2.1);'
        optimum = 'fopt = offsets[observed_func-1];'
        source = source.replace('ResultsArray[10][30][16]', 'ResultsArray[12][30][16]')
    else:
        source = (ROOT / 'downloads/lshade_rsp.cpp').read_text(encoding='utf-8')
        signature = 'double cec_17_(double* HostVector,int func_num)'
        initialize = 'opt.Initialize(int(75*std::pow(GNVars,2.0/3.0)),GNVars,observed_func,1.0,0.25,0.17);'
        optimum = 'fopt[0] = offsets[observed_func-1];'
    source = source[:source.index('int main()')]
    source = re.sub(r'#include "cec(?:17|21|22)_test_func.cpp"', '#include "benchmark.cpp"', source)
    source = source.replace('cec17_test_func', 'cec22_test_func')
    # This array allocation is released inside L-SHADE-RSP's weighted mean.
    # Correct only its deallocation; numerical operations remain unchanged.
    source = source.replace('delete Weights;', 'delete[] Weights;')
    source = replace_function(source, signature, 'double v=observed_eval(HostVector); ++NFEval; return v;')
    # The upstream checkpoint arrays are unused; the independent hook handles
    # recording and avoids fixed-array writes when adapting to another suite.
    save = re.search(r'void SaveBestValues\([^)]*\)', source)
    if save:
        source = replace_function(source, save.group(0), '')
    insert = source.index(signature)
    source = source[:insert] + HOOK + source[insert:]
    cycle = 'opt.MainCycle(0);' if name == 'L-SHADE-RSP' else 'opt.MainCycle();'
    source += '''
int main(int argc, char** argv) {
    try {
        observed_start(argc,argv);
        GNVars=observed_dim; MaxFEval=observed_budget; NFEval=0;
        unsigned s=static_cast<unsigned>(std::stoul(argv[4]));
        generator_uni_i.seed(s); generator_uni_r.seed(s+100); generator_norm.seed(s+200);
        generator_cachy.seed(s+300); generator_uni_i_2.seed(s+400);
        globalbest=std::numeric_limits<double>::infinity(); globalbestinit=false; LastFEcount=0;
        OPTIMUM
        Optimizer opt;
        INITIALIZE
        try { CYCLE } catch(const BudgetExhausted&) {}
        observed_finish(argv);
        return 0;
    } catch(const std::exception& e) { std::cerr << e.what() << std::endl; return 2; }
}
'''.replace('OPTIMUM', optimum).replace('INITIALIZE', initialize).replace('CYCLE',cycle)
    return HEADERS+source

def make_mls(repair_bounds=True):
    header = (MLS / 'de.h').read_text(encoding='utf-8', errors='replace')
    search = (MLS / 'search_algorithm.cpp').read_text(encoding='utf-8', errors='replace')
    algorithm = (MLS / 'mls_lshade.cpp').read_text(encoding='utf-8', errors='replace')
    search = search.replace('#include"de.h"','')
    if repair_bounds:
        old='gl_func(individual,  &fitness, problem_size, 1, function_number);'
        assert search.count(old)==1
        search=search.replace(old,'''bool repaired=false;
  for(int j=0;j<problem_size;++j) {
      double bounded=std::clamp(individual[j],-100.0,100.0);
      if(bounded != individual[j]) repaired=true;
      individual[j]=bounded;
  }
  if(repaired) ++observed_bound_repairs;
  gl_func(individual, &fitness, problem_size, 1, function_number);''')
    algorithm = algorithm.replace('#include"de.h"','').replace('#include<bits/stdc++.h>','')
    # Upstream recording can write past records[30][16] during DSCG. Replace
    # that recorder only; objective calls are recorded by the independent hook.
    search = search.replace('records[run_id][k]', 'unused_record')
    algorithm = algorithm.replace('records[run_id][k]', 'unused_record')
    globals_ = '''
#include "benchmark.cpp"
double *OShift,*M,*y,*z,*x_bound;
int ini_flag=0,n_flag,func_flag,*SS;
int g_function_number,g_problem_size,g_pop_size,g_memory_size,kind_function,function_name,run_id=0;
unsigned int g_max_num_evaluations;
double g_p_best_rate,g_arc_rate,records[30][16],unused_record;
Fitness g_optimize_fitness;
void (*gl_func)(double*,double*,int,int,int);
'''
    wrapper = '''
void counted_func(double* x,double* f,int d,int n,int id) { *f=observed_eval(x); }
int main(int argc,char** argv) {
    try {
        observed_start(argc,argv);
        g_problem_size=observed_dim; g_function_number=observed_func;
        g_max_num_evaluations=observed_budget; g_pop_size=18*observed_dim;
        g_memory_size=std::round(0.06*observed_dim*observed_dim);
        g_arc_rate=2.6; g_p_best_rate=0.11; g_optimize_fitness=offsets[observed_func-1];
        std::srand(static_cast<unsigned>(std::stoul(argv[4]))); gl_func=&counted_func;
        MLS_LSHADE opt;
        try { opt.run(); } catch(const BudgetExhausted&) {}
        observed_finish(argv); return 0;
    } catch(const std::exception& e) { std::cerr << e.what() << std::endl; return 2; }
}
'''
    return HEADERS+header+globals_+HOOK+search+algorithm+wrapper

def build_native(force=False):
    BUILD.mkdir(exist_ok=True)
    shutil.copytree(BENCHMARK / 'input_data', BUILD / 'input_data', dirs_exist_ok=True)
    (BUILD / 'benchmark.cpp').write_text(benchmark_source(), encoding='utf-8')
    jobs = {name: make_shade(name) for name in ('NL-SHADE-LBC','NL-SHADE-LBC-paper-rank','NL-SHADE-RSP','L-SHADE-RSP')}
    jobs['MLS-LSHADE'] = make_mls()
    jobs['MLS-LSHADE-source'] = make_mls(repair_bounds=False)
    globals_ = '\ndouble *OShift,*M,*y,*z,*x_bound;\nint ini_flag=0,n_flag,func_flag,*SS;\n'
    export = '__declspec(dllexport)' if os.name == 'nt' else '__attribute__((visibility("default")))'
    jobs['cec2022'] = HEADERS+'#include "benchmark.cpp"'+globals_+'\nextern "C" '+export+' void evaluate(double* x,double* f,int d,int n,int id) { cec22_test_func(x,f,d,n,id); }\n'
    commands = compiler()
    record = {'compiler':commands, 'artifacts':{},
              'benchmark_data':{p.name:sha256(p) for p in sorted((BUILD/'input_data').glob('*.txt'))}}
    for name, source in jobs.items():
        src = BUILD / (name+'.cpp')
        suffix = ('.dll' if os.name == 'nt' else '.so') if name=='cec2022' else ('.exe' if os.name == 'nt' else '')
        target = BUILD / (name+suffix)
        fingerprint = hashlib.sha256((source+benchmark_source()).encode()).hexdigest()
        stamp = BUILD / (name+'.sha256')
        if force or not target.exists() or not stamp.exists() or stamp.read_text()!=fingerprint:
            src.write_text(source, encoding='utf-8')
            cmd = commands+['-std=c++17','-O2','-fno-fast-math',str(src),'-o',str(target)]
            if name=='cec2022':
                cmd += ['-shared'] + ([] if os.name=='nt' else ['-fPIC'])
            print('Building',name,flush=True)
            subprocess.run(cmd, check=True, cwd=BUILD)
            stamp.write_text(fingerprint)
        record['artifacts'][name]={'generated_source_sha256':fingerprint,'binary_sha256':sha256(target)}
    (BUILD / 'manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    return record
