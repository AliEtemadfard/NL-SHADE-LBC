"""Prepare official sources and native tools inside the project directory."""
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def setup():
    from reproduction.native import compiler,build_native
    from reproduction.sources import prepare_sources
    try:
        compiler()
    except RuntimeError:
        subprocess.run([sys.executable,'-m','pip','--isolated','install','--target',str(ROOT/'.tools'),
                        'ziglang==0.15.2'],check=True)
    prepare_sources()
    build_native()

if __name__=='__main__':
    setup()
