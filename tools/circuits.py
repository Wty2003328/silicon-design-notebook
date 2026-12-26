"""Rebuild one or all CircuitikZ sources. Run from the repository root."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path('figures/circuits')
sources = {p.stem: p for p in root.glob('*.tex')}
if not sources:
    raise SystemExit('Run from the repository root')
for stem in sys.argv[1:] or sorted(sources):
    if stem not in sources:
        raise SystemExit(f'Unknown circuit {stem}')
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp) / sources[stem].name
        shutil.copyfile(sources[stem], source)
        subprocess.run(['tectonic', '--untrusted', '-r', '0', source.name], cwd=temp, check=True)
        subprocess.run(['pdftoppm', '-scale-to', '1680', '-singlefile', '-png',
                        stem + '.pdf', stem], cwd=temp, check=True)
        shutil.copyfile(source.with_suffix('.png'), sources[stem].with_suffix('.png'))
