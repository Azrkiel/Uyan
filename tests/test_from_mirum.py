"""The tool that copies from Mirum: what it changes, and that it refuses what is not as its list says."""
import json
from pathlib import Path

import pytest
from tools import from_mirum

KNOWN = {'packages': {'engines': 'uyan.engines', 'engines.old': 'uyan.old'}, 'places': [['backend/engines/', 'src/uyan/engines/']]}


def made(text, path='a.py', **change):
    return from_mirum.made(text.encode(), path, change, KNOWN).decode()


def test_only_imports_get_new_names_and_the_longest_name_counts():
    assert made('from engines import car\nfrom engines.old import x\nimport enginesx\nengines = "from engines"\n') == 'from uyan.engines import car\nfrom uyan.old import x\nimport enginesx\nengines = "from engines"\n'


def test_what_is_dropped_goes_with_its_decorators_and_its_remark():
    text = 'A = 1\n\n\n# about f\n@keep\ndef f():\n    pass\n\n\ndef g():\n    pass\n'
    assert made(text, drop=['f']) == 'A = 1\n\n\ndef g():\n    pass\n'
    with pytest.raises(SystemExit, match='h to drop'):
        made(text, drop=['h'])


def test_a_swap_has_to_be_there_exactly_once():
    assert made('a b\n', 'a.md', swap=[['a', 'c']]) == 'c b\n'
    for text in ('b\n', 'a a\n'):
        with pytest.raises(SystemExit, match='not once'):
            made(text, 'a.md', swap=[['a', 'c']])


def test_a_cut_goes_from_one_text_up_to_another():
    assert made('a\nb\nc\nd\n', 'a.md', cut=[['b\n', 'd']]) == 'a\nd\n'
    for text in ('a\nd\n', 'b\nb\nd\n', 'd\nb\n'):
        with pytest.raises(SystemExit, match='not there once'):
            made(text, 'a.md', cut=[['b\n', 'd']])


def test_every_copy_is_here_and_every_change_has_a_reason():
    known = json.loads(from_mirum.LIST.read_text(encoding='utf-8'))
    here = from_mirum.files(known)
    assert all((Path(from_mirum.HERE) / to).is_file() for to in here) and set(known['changes']) <= set(here)
    assert all(c['why'].endswith('.') and len(c) > 1 for c in known['changes'].values())
