"""Execute the control notebook in a fresh kernel and save verified outputs."""
from pathlib import Path
import nbformat
from nbclient import NotebookClient
from jupyter_client import KernelManager
import sys

ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'Reproduce_NL_SHADE_LBC.ipynb'
nb=nbformat.read(path,as_version=4)
manager=KernelManager(kernel_name='python3')
manager.kernel_spec.argv[0]=sys.executable
client=NotebookClient(nb,km=manager,timeout=600,resources={'metadata':{'path':str(ROOT)}})
try:
    client.execute()
finally:
    if manager.has_kernel:
        manager.shutdown_kernel(now=True)
nbformat.validate(nb)
errors=[out for cell in nb.cells if cell.cell_type=='code' for out in cell.outputs if out.output_type=='error']
assert not errors,errors
nb.metadata['validation']={'fresh_kernel':True,'interpreter':sys.executable,
                           'code_cells':sum(c.cell_type=='code' for c in nb.cells),'errors':0}
nbformat.write(nb,path)
print(f'Fresh-kernel notebook execution passed: {sum(c.cell_type=="code" for c in nb.cells)} code cells.')
