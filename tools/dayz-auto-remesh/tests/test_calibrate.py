import math

import pytest

from dayz_auto_remesh.open_backend import calibrate
from dayz_auto_remesh.open_backend.engine import EngineAttempt


def _ok(crease, target, ratio=0.27):
    faces = max(1, int(round(target * ratio)))
    return EngineAttempt(
        status="ok", seconds=0.01, faces=faces, out_obj="candidate.obj"
    )


def _score_by_crease(mapping):
    return lambda attempt: mapping[attempt.crease]


def test_face_calibration_converges_within_two_retries():
    calls = []

    def engine(crease, target):
        calls.append((crease, target))
        return _ok(crease, target)

    result = calibrate.calibrate(
        target_faces=5000,
        crease_candidates=[30],
        engine=engine,
        score=_score_by_crease({30: 0.5}),
    )

    assert len(calls) <= 3
    assert len(result.attempts) == len(calls)
    assert abs(result.chosen.faces - 5000) / 5000.0 <= 0.03
    assert result.chosen.score == 0.5


def test_timeout_candidate_is_recorded_and_skipped():
    def engine(crease, target):
        if crease == 30:
            return EngineAttempt(status="timeout", seconds=2.0, faces=0)
        return _ok(crease, target)

    result = calibrate.calibrate(
        target_faces=1000,
        crease_candidates=[30, 60],
        engine=engine,
        score=_score_by_crease({30: 1.0, 60: 2.0}),
    )

    statuses = [(item.crease, item.status) for item in result.attempts]
    assert (30, "timeout") in statuses
    assert result.chosen.crease == 60


def test_all_candidates_failing_raise_engine_failed():
    def engine(crease, target):
        return EngineAttempt(status="error", seconds=0.1, faces=0)

    with pytest.raises(calibrate.EngineFailed) as raised:
        calibrate.calibrate(
            target_faces=1000,
            crease_candidates=[30, 45, 60],
            engine=engine,
            score=lambda attempt: 1.0,
        )
    error = raised.value
    assert error.code == "ENGINE_FAILED"
    assert error.calibration.chosen is None
    assert len(error.calibration.attempts) == 3


def test_score_picks_the_minimum_and_ties_go_to_the_smaller_crease():
    def engine(crease, target):
        return _ok(crease, target, ratio=1.0)

    result = calibrate.calibrate(
        target_faces=1000,
        crease_candidates=[60, 45, 30],
        engine=engine,
        score=_score_by_crease({30: 1.0, 45: 0.5, 60: 0.5}),
    )

    assert result.chosen.crease == 45


def test_infinite_score_is_recorded_as_null_but_still_chosen_last():
    def engine(crease, target):
        return _ok(crease, target, ratio=1.0)

    result = calibrate.calibrate(
        target_faces=1000,
        crease_candidates=[30],
        engine=engine,
        score=lambda attempt: math.inf,
    )

    assert result.chosen is not None
    assert result.as_json()["chosen"]["score"] is None


class StepClock:
    def __init__(self, step=10):
        self.value = 0
        self.step = step

    def __call__(self):
        value = self.value
        self.value += self.step
        return value


def test_an_exhausted_budget_returns_the_best_seen():
    def engine(crease, target):
        return _ok(crease, target, ratio=1.0)

    result = calibrate.calibrate(
        target_faces=1000,
        crease_candidates=[30, 45, 60],
        engine=engine,
        score=_score_by_crease({30: 2.0, 45: 1.0, 60: 0.5}),
        budget_seconds=35,
        clock=StepClock(),
    )

    assert result.chosen.crease == 30
    assert result.budget_exhausted is True
    assert result.attempts
