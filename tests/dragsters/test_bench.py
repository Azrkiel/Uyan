"""A race car as a person gives it: what is found, what is refused, and what the document says of the cars that Mirum found."""
import copy
import json
import re
from pathlib import Path

import pytest
from uyan import bench, cli
from uyan.benches import co2_cars
from uyan.dragsters.race import cars

BEST = co2_cars.BENCHES[0].example


def quiet(text):
    pass


def changed(**more) -> dict:
    return {'car': {**copy.deepcopy(BEST['car']), **more}}


@pytest.mark.parametrize('season', cars.SEASONS)
def test_the_cars_that_mirum_found_pass_and_run_as_the_document_says(season):
    report = co2_cars.co2_car({'car': cars.load(season).record()}, None, quiet, beat=2.0)
    page = (Path(__file__).resolve().parents[2] / 'docs/co2-cars.md').read_text(encoding='utf-8')
    said = float(re.search(rf'\| {season} \|[^\n]*?\| ([\d.]+) s \|', page)[1])
    assert report.passed and report.data['time_s'] == pytest.approx(said, abs=6e-4) and report.data['air_from'].startswith('3D')
    assert report.data['spread']['races_won'] == 1.0


def test_a_change_is_seen_in_the_rules_the_air_and_the_time():
    wide = co2_cars.co2_car(changed(rear={**BEST['car']['rear'], 'width': 20.0}), None, quiet)
    assert 'Rear wheel width at the track' in [c['name'] for c in wide.checks if not c['passed']] and wide.data['air_from'] == 'quick estimate'
    heavy = co2_cars.co2_car(changed(density=0.25), None, quiet)
    assert heavy.data['time_s'] > co2_cars.co2_car(changed(density=0.13), None, quiet).data['time_s'] + 0.05


@pytest.mark.parametrize('change, says', [({'season': '1999'}, 'season'), ({'stations': []}, 'two sections'), ({'front': 3}, 'Not a race car'), ({'wings': 2}, 'wings')])
def test_what_is_no_car_is_refused_in_words(change, says):
    with pytest.raises(bench.DesignError, match=says):
        co2_cars.co2_car(changed(**change), None, quiet)


def test_from_the_command_and_back_again(tmp_path, capsys):
    (tmp_path / 'my.json').write_text(json.dumps(BEST), encoding='utf-8')
    assert cli.main(['test', str(tmp_path / 'my.json'), '--beat', '0.95', '--out', str(tmp_path / 'a')]) == 0
    folder = next((tmp_path / 'a').iterdir())
    said, card = capsys.readouterr().out, (folder / 'scorecard.md').read_text(encoding='utf-8')
    assert 'Against 0.95 s' in said and '## Where the drag comes from' in card and 'Against 0.950 s' in card and 'nan' not in card.lower()
    assert bench.opened(folder)[1]['car'] == BEST['car'] and cli.main(['test', str(folder), '--no-files', '--json']) == 0
    assert json.loads(capsys.readouterr().out)[0]['test'] == 'co2-car'
