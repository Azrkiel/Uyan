"""A circuit, from a KiCad schematic or a SPICE deck."""
from __future__ import annotations

import tempfile
from pathlib import Path

from ..bench import Bench, Report


class _Lines:
    """Keeps what ``simulate`` prints."""

    def __init__(self, say):
        self.lines, self.progress = [], say

    def line(self, text: str = '') -> None:
        self.lines.append(text)

    def settle(self) -> None:
        pass

    bold = dim = bad = staticmethod(lambda text: text)


def read(path: Path):
    from ..circuits import project
    return project.find(path)


def circuit(design, folder, say, *, run: str | None = None, models=()) -> Report:
    from ..circuits import simulate
    told = _Lines(say)
    with tempfile.TemporaryDirectory() as spare:
        files, refusal = simulate.simulate(design.file, analysis=run, models=models, folder=folder or Path(spare), screen=told)
    checks = [{'name': 'The circuit can be simulated', 'passed': refusal is None, 'says': simulate.message(refusal) if refusal else ''}]
    return Report(f'Circuit {design.file.stem}', [], checks, 'Each part is as good as its model. Heat, wires and copper on the board are not simulated.', lines=told.lines, files=files)


BENCHES = [Bench('circuit', 'Circuit', 'The voltage of every net and the current and power of every part, at rest, over time and over frequency, with noise, distortion and stability where asked.', circuit, read=read,
                 files=('.kicad_pro', '.kicad_sch', '.cir', '.sp', '.spice', '.net', '.ckt'),
                 options=(('--run', {'metavar': 'ANALYSIS', 'help': 'what to run, like ".tran 1u 10m" or ".ac dec 20 10 1meg"'}), ('--models', {'type': Path, 'action': 'append', 'metavar': 'FOLDER', 'help': 'another folder with model files that the circuit may read'})))]
