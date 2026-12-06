"""Keep test artifacts inside the checkout, including on restricted Windows hosts."""
from pathlib import Path

def pytest_configure(config):
    root=Path(config.rootpath).resolve()
    parent=root/'tmp'
    parent.mkdir(exist_ok=True)
    if config.option.basetemp is None:
        target=(parent/'pytest').resolve()
        if not target.is_relative_to(parent.resolve()):
            raise RuntimeError('Test temporary directory must stay inside the project tmp directory')
        config.option.basetemp=str(target)
