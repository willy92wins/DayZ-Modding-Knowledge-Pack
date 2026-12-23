"""Pure-Python verdict logic for a dayz-auto-remesh result document.

This module never imports Blender. It reads the JSON document written by the
in-Blender driver and decides whether the measured remesh is acceptable.

Only the canonical ``dayz-auto-remesh-result-v1`` fields are read:

* ``topo.tris``
* ``topo.components``
* ``topo.nonmanifold_edges``
* ``topo.nonmanifold_verts``
* ``geo.p95_sym_pct_diag``

A value that is missing, not a finite non-negative number, or a boolean fails
the check named ``invalid_field:<leaf>``. Unit-less aliases (``p95``,
``pieces``, ``nm_edges``...) are deliberately not accepted.
"""

import math

SCHEMA_VERSION = "dayz-auto-remesh-result-v1"


def _number(value):
    """Return ``value`` as a finite non-negative float, or ``None``."""

    if isinstance(value, bool):
        return None
    if not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or number < 0:
        return None
    return number


def _add(checks, name, ok, observed=None, limit=None):
    item = {"name": name, "ok": bool(ok)}
    if observed is not None:
        item["observed"] = observed
    if limit is not None:
        item["limit"] = limit
    checks.append(item)


def _canonical(result, section, key):
    mapping = result.get(section)
    if not isinstance(mapping, dict):
        return None
    return mapping.get(key)


def _limit_check(checks, name, field, raw, limit):
    value = _number(raw)
    if value is None:
        _add(checks, "invalid_field:" + field, False, raw, limit)
    else:
        _add(checks, name, value <= float(limit), raw, limit)


def _valid_check(checks, field, raw):
    """Require a finite non-negative number, without comparing it to a limit."""

    if _number(raw) is None:
        _add(checks, "invalid_field:" + field, False, raw)


def evaluate(result, max_tris=None, max_p95_pct=0.5, max_pieces=1,
             require_manifold=True):
    """Return ``{"verdict": "PASS"|"FAIL", "checks": [...]}``.

    Strict v1: the schema version and an ``"ok"`` status are mandatory, and
    every number a check reads must be a finite, non-negative int/float. A
    failure to meet the schema/field contract is a FAIL, never a silent pass.
    """

    checks = []
    result = result if isinstance(result, dict) else {}

    schema = result.get("schema_version")
    _add(checks, "schema_version", schema == SCHEMA_VERSION, schema,
         SCHEMA_VERSION)

    status = result.get("status")
    _add(checks, "status", status == "ok", status, "ok")

    if max_tris is not None:
        _limit_check(
            checks,
            "tris",
            "tris",
            _canonical(result, "topo", "tris"),
            max_tris,
        )
    else:
        _valid_check(checks, "tris", _canonical(result, "topo", "tris"))

    if max_p95_pct is not None:
        _limit_check(
            checks,
            "p95_pct_diag",
            "p95_sym_pct_diag",
            _canonical(result, "geo", "p95_sym_pct_diag"),
            max_p95_pct,
        )

    if max_pieces is not None:
        _limit_check(
            checks,
            "pieces",
            "components",
            _canonical(result, "topo", "components"),
            max_pieces,
        )

    if require_manifold:
        edges = _canonical(result, "topo", "nonmanifold_edges")
        edges_value = _number(edges)
        if edges_value is None:
            _add(checks, "invalid_field:nonmanifold_edges", False, edges, 0)
        else:
            _add(checks, "manifold_edges", edges_value == 0.0, edges, 0)

        verts = _canonical(result, "topo", "nonmanifold_verts")
        verts_value = _number(verts)
        if verts_value is None:
            _add(checks, "invalid_field:nonmanifold_verts", False, verts, 0)
        else:
            _add(checks, "manifold_verts", verts_value == 0.0, verts, 0)

    verdict = "PASS" if all(check["ok"] for check in checks) else "FAIL"
    return {"verdict": verdict, "checks": checks}
