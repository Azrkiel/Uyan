"""Run one evaluation many times and tell every result that differs from the first."""
import collections
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, '.')
from tests.aircraft.test_comparison import elite_for, shaped_example
from uyan.aircraft.glider.calibration import initial
from uyan.aircraft.glider.comparison import compare_shape
from uyan.aircraft.glider.model import evaluate_candidate

start, seen = time.time(), collections.Counter()
i = 0
while time.time() - start < 60 * 8 and i < int(sys.argv[1]) * 5:
    i += 1
    req, request, gl = shaped_example()
    first = evaluate_candidate(gl, request, req, initial(), 'sheet_foam')
    report = compare_shape(req, initial(), elite_for(gl), Path(tempfile.mkdtemp()))
    for name, r in (('first', first), ('baseline', report['baseline']['result']), ('shaped', report['shaped']['result'])):
        text = json.dumps({k: repr(v) for k, v in r.items() if k not in ('traceback', 'id', 'wing', 'fuselage', 'tail')}, sort_keys=True)
        seen[name, text] += 1
        if seen[name, text] == 1:
            print(i, name, text[:3500], flush=True)
print(i, 'rounds', [(k[0], n) for k, n in seen.items()])
