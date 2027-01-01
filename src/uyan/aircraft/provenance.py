"""Source/runtime binding without reading credentials or mutable job data."""
from functools import lru_cache
import hashlib
from importlib.metadata import version
from pathlib import Path
import platform

from uyan.aircraft import VERSION
from uyan.aircraft.core import digest


@lru_cache(maxsize=1)
def provenance():
    root = Path(__file__).resolve().parents[1]
    paths = list((root / 'aircraft').rglob('*.py'))
    paths += list((root / 'aircraft/data').glob('*.json'))
    paths += list((root / 'gliders/model').glob('*.py'))
    paths += [root / 'gliders' / name for name in ('spec.py', 'limits.py', 'design_spec.py')]
    paths += [root / 'air' / name for name in ('airfoil.py', 'avl.py', 'lifting_line.py')]
    hashes = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
    runtime = {key: version(key) for key in ('aerosandbox', 'neuralfoil', 'numpy', 'scipy', 'trimesh', 'casadi')}
    runtime['python'] = platform.python_version()
    fingerprint = digest(dict(sources=hashes, runtime=runtime))
    return dict(cem_version=VERSION + '+' + fingerprint[:12], implementation_sha256=fingerprint,
                source_hashes=hashes, runtime=runtime)
