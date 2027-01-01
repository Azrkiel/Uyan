"""The documents: every link to a file leads somewhere, and every test is in the readme."""
import re
from pathlib import Path

import pytest
from uyan import bench

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('page', [ROOT / 'README.md', *sorted((ROOT / 'docs').rglob('*.md'))], ids=lambda p: p.relative_to(ROOT).as_posix())
def test_links_lead_somewhere(page):
    text = page.read_text(encoding='utf-8')
    links = [x for x in re.findall(r'\]\(([^)\s]+)\)', text) if not re.match(r'https?:|#|mailto:', x)]
    assert not [x for x in links if not (page.parent / x.split('#')[0]).exists()]


@pytest.mark.parametrize('page', sorted((ROOT / 'docs').rglob('*.md')), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_files_that_are_named_are_here(page):
    named = re.findall(r'`((?:src|tests|tools|examples|docs)/[^`\s*]+)`', page.read_text(encoding='utf-8'))
    assert not [x for x in named if not (ROOT / x).exists()]


def test_the_readme_has_a_row_for_every_test():
    text = (ROOT / 'README.md').read_text(encoding='utf-8')
    assert not [b.key for b in bench.every() if f'`{b.key}`' not in text]
