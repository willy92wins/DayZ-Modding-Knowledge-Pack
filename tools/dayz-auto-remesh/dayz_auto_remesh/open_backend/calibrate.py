"""Crease search and face-count calibration for the open backend.

Standard library only. The engine and the scorer are injected callables, so
the search can be tested without Blender or Instant Meshes.

The engine's ``-f`` argument is not the final face count. Start from the
requested target, measure the output, and when the error is above 3 % retry
once with ``round(target * target / faces_out)``, clamped to the previous
argument's ``[0.25x, 4x]``. At most two retries are allowed per candidate.
"""

import inspect
import math
import time
from dataclasses import dataclass

from .engine import EngineError

ADEQUATE_RATIO = 0.03
MAX_ATTEMPTS_PER_CANDIDATE = 3
TARGET_MIN_FACTOR = 0.25
TARGET_MAX_FACTOR = 4.0
PIECE_PENALTY = 5.0
NONMANIFOLD_PENALTY = 50.0


@dataclass
class CandidateResult:
    crease: int
    target_arg: int
    faces: int
    seconds: float
    status: str
    score: float = None
    out_obj: str = None

    def as_json(self):
        return {
            "crease": int(self.crease),
            "target_arg": int(self.target_arg),
            "faces": int(self.faces),
            "seconds": float(self.seconds),
            "status": str(self.status),
            "score": _json_score(self.score),
        }


@dataclass
class CalibrationResult:
    attempts: list
    chosen: CandidateResult = None
    budget_exhausted: bool = False

    def as_json(self):
        return {
            "attempts": [item.as_json() for item in self.attempts],
            "chosen": None if self.chosen is None else self.chosen.as_json(),
            "budget_exhausted": bool(self.budget_exhausted),
        }


class EngineFailed(EngineError):
    def __init__(self, calibration):
        super().__init__(
            "ENGINE_FAILED",
            "no crease candidate produced a mesh",
            calibration=calibration,
        )


def _json_score(value):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return round(number, 6)


def combined_score(p95_pct_diag, components, nonmanifold_edges):
    """``p95`` plus 5 per extra piece and 50 if any non-manifold edge."""

    extra = max(0, int(components) - 1)
    penalty = NONMANIFOLD_PENALTY if int(nonmanifold_edges) > 0 else 0.0
    return float(p95_pct_diag) + PIECE_PENALTY * extra + penalty


def _attempt_fields(result):
    return (
        int(getattr(result, "faces", 0) or 0),
        float(getattr(result, "seconds", 0.0) or 0.0),
        str(getattr(result, "status", "error")),
        getattr(result, "out_obj", None),
    )


def _next_target(current, target, faces):
    proposed = round(float(target) * float(target) / float(faces))
    low = max(1, int(round(current * TARGET_MIN_FACTOR)))
    high = max(low, int(round(current * TARGET_MAX_FACTOR)))
    proposed = int(min(max(proposed, low), high))
    if proposed == current:
        return None
    return max(1, proposed)


def _apply_score(score, best):
    if best is None:
        return None
    try:
        best.score = float(score(best))
    except (TypeError, ValueError):
        best.score = math.inf
    return best


def _call_engine(engine, crease, faces, remaining):
    """Call ``engine(crease, faces[, remaining_seconds])``.

    The optional third argument lets the caller cap the in-flight attempt at
    the time left in the global budget; two-argument engines still work.
    """
    try:
        parameters = inspect.signature(engine).parameters.values()
        accepts = sum(
            1 for p in parameters
            if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
        ) >= 3 or any(p.kind == p.VAR_POSITIONAL for p in parameters)
    except (TypeError, ValueError):
        accepts = False
    if accepts:
        return engine(crease, faces, remaining)
    return engine(crease, faces)


def _run_candidate(crease, target_faces, engine, score, deadline, clock,
                   max_attempts):
    attempts = []
    best = None
    current = int(target_faces)
    for index in range(max_attempts):
        if deadline is not None:
            remaining = deadline - clock()
            if remaining <= 0:
                return attempts, _apply_score(score, best), True
        else:
            remaining = None
        raw = _call_engine(engine, crease, current, remaining)
        faces, seconds, status, out_obj = _attempt_fields(raw)
        item = CandidateResult(
            crease=int(crease),
            target_arg=int(current),
            faces=faces,
            seconds=seconds,
            status=status,
            score=None,
            out_obj=out_obj,
        )
        attempts.append(item)
        if deadline is not None and clock() >= deadline:
            if status == "ok" and faces > 0 and (
                best is None
                or abs(faces - target_faces) < abs(best.faces - target_faces)
            ):
                best = item
            return attempts, _apply_score(score, best), True
        if status != "ok" or faces <= 0:
            break
        if best is None or abs(faces - target_faces) < abs(
            best.faces - target_faces
        ):
            best = item
        error = abs(faces - target_faces) / float(target_faces)
        if error <= ADEQUATE_RATIO or index == max_attempts - 1:
            break
        following = _next_target(current, target_faces, faces)
        if following is None:
            break
        current = following

    return attempts, _apply_score(score, best), False


def calibrate(target_faces, crease_candidates, engine, score,
              budget_seconds=600.0, max_attempts=MAX_ATTEMPTS_PER_CANDIDATE,
              clock=time.monotonic):
    """Search crease candidates and return the best calibrated attempt.

    Raises :class:`EngineFailed` (carrying every recorded attempt) when no
    candidate produced a mesh. When the budget runs out the best result seen so
    far is returned.
    """

    target_faces = int(target_faces)
    if target_faces <= 0:
        raise ValueError("target_faces must be positive")
    candidates = [int(value) for value in crease_candidates]
    if not candidates:
        raise ValueError("crease_candidates is empty")

    started = clock()
    deadline = None
    if budget_seconds is not None:
        deadline = started + float(budget_seconds)

    attempts = []
    best = None
    exhausted = False
    for crease in candidates:
        if deadline is not None and clock() >= deadline:
            exhausted = True
            break
        found, candidate_best, hit_budget = _run_candidate(
            crease, target_faces, engine, score, deadline, clock,
            max_attempts,
        )
        attempts.extend(found)
        if candidate_best is not None:
            if best is None or (
                _score_key(candidate_best) < _score_key(best)
            ):
                best = candidate_best
        if hit_budget:
            exhausted = True
            break

    calibration = CalibrationResult(
        attempts=attempts,
        chosen=best,
        budget_exhausted=exhausted,
    )
    if best is None:
        raise EngineFailed(calibration)
    return calibration


def _score_key(candidate):
    value = candidate.score
    if value is None:
        value = math.inf
    return (float(value), int(candidate.crease))
