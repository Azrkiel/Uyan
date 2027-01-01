"""Names and places of files."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path


def slug(text: str) -> str:
    """A file name part from outside text: a-z, 0-9 and dashes, never a name Windows keeps for itself."""
    name = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')[:40].strip('-') or 'part'
    return f'part-{name}' if re.fullmatch(r'con|prn|aux|nul|com\d|lpt\d', name) else name


def config_folder() -> Path:
    """Where Uyan keeps what it fetched, for the next time."""
    if os.environ.get('UYAN_HOME'):
        return Path(os.environ['UYAN_HOME'])
    if os.name == 'nt':
        return Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'Uyan'
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'uyan'


def safe(data: dict) -> str:
    """Data for a page. Names and notes can come from a model or a file: nothing in them may end the script element."""
    text = json.dumps(data, allow_nan=False)
    return text.replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
