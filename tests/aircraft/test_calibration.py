from uyan.aircraft.glider import calibration


def test_drag_update_changes_calibration_version_deterministically():
    base_version = calibration.version(calibration.initial())
    first = calibration.update_drag(calibration.initial(), [1.5])
    second = calibration.update_drag(calibration.initial(), [1.5])

    assert calibration.version(first) != base_version
    assert calibration.version(first) == calibration.version(second)
