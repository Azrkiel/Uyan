"""The command: what it lists, what it takes, and what it says when it cannot."""
import json

import pytest
from uyan import bench, cli


def run(capsys, *said):
    code = cli.main([str(s) for s in said])
    out = capsys.readouterr()
    return code, out.out, out.err


def test_every_bench_has_a_name_of_its_own_and_says_what_it_finds_out(capsys):
    benches = bench.every()
    assert len({b.key for b in benches}) == len(benches) > 0 and all(b.tests.endswith('.') and (b.example or b.files) for b in benches)
    code, out, _ = run(capsys, 'list')
    assert code == 0 and all(b.key in out and b.tests in out for b in benches)


@pytest.mark.parametrize('b', [b for b in bench.every() if b.example], ids=lambda b: b.key)
def test_an_example_is_known_again_and_only_by_its_own_bench(b, tmp_path, capsys):
    file = tmp_path / 'design.json'
    assert run(capsys, 'example', b.key, file)[0] == 0
    assert [x.key for x in bench.every() if x.knows(json.loads(file.read_text(encoding='utf-8')))] == [b.key]
    code, _, err = run(capsys, 'example', b.key, file)
    assert code == 2 and 'there already' in err


def test_a_design_is_tested_saved_and_told(tmp_path, capsys):
    good, bad = tmp_path / 'good.json', tmp_path / 'bad.json'
    design = bench.called('beam').example
    good.write_text(json.dumps(design), encoding='utf-8')
    bad.write_text(json.dumps({**design, 'tip_force_n': 500.0}), encoding='utf-8')
    code, out, _ = run(capsys, 'test', good, '--out', tmp_path / 'out')
    assert code == 0 and '5 of 5 checks passed' in out
    folder = next((tmp_path / 'out').iterdir())
    assert {p.name for p in folder.iterdir()} == {'scorecard.md', 'report.json'} and '5 of 5 passed' in (folder / 'scorecard.md').read_text(encoding='utf-8')
    kept = json.loads((folder / 'report.json').read_text(encoding='utf-8'))
    assert kept['data']['samples'] and kept['lines'] == []  # the numbers behind it, and not their names among what is read
    code, out, _ = run(capsys, 'test', good, bad, '--no-files', '--json')
    told = json.loads(out)
    assert code == 1 and [t['passed'] for t in told] == [True, False] and told[0]['test'] == 'beam'


@pytest.mark.parametrize('text, says', [('', 'not JSON'), ('[]', 'no design that Uyan knows'), ('{"family": "spoon"}', 'no design that Uyan knows'), (None, 'cannot be read')])
def test_anything_else_is_refused_in_words(text, says, tmp_path, capsys):
    file = tmp_path / 'design.json'
    if text is not None:
        file.write_text(text, encoding='utf-8')
    code, _, err = run(capsys, 'test', file, '--out', tmp_path / 'out')
    assert code == 2 and says in err and not (tmp_path / 'out').exists()


def test_a_test_or_a_folder_that_is_not_there_is_named(tmp_path, capsys):
    assert 'There is no test called "spoon"' in run(capsys, 'example', 'spoon')[2]
    assert 'There is no design in' in run(capsys, 'test', tmp_path)[2]
    assert 'Nothing measured is kept for "beam"' in run(capsys, 'compare', 'beam')[2]
