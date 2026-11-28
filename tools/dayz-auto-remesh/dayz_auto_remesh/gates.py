"""Pure-Python verdict logic for a dayz-auto-remesh result document.

This module never imports Blender. It reads the JSON document written by the
in-Blender driver and decides whether the measured remesh is acceptable.
"""


def _number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _first(mapping, keys):
    if not isinstance(mapping, dict):
        return None
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return None


def _add(checks, name, ok, observed=None, limit=None):
    item = {"name": name, "ok": bool(ok)}
    if observed is not None:
        item["observed"] = observed
    if limit is not None:
        item["limit"] = limit
    checks.append(item)


def evaluate(result, max_tris=None, max_p95_pct=0.5, max_pieces=1,
             require_manifold=True):
    """Return ``{"verdict": "PASS"|"FAIL", "checks": [...]}``.

    A non-``ok`` status always fails. Missing numeric fields fail the check
    that reads them; a missing status is tolerated so a caller can gate a
    document that only carries measurements.
    """

    checks = []
    result = result if isinstance(result, dict) else {}
    topo = result.get("topo") if isinstance(result.get("topo"), dict) else {}
    geo = result.get("geo") if isinstance(result.get("geo"), dict) else {}

    status = result.get("status")
    _add(checks, "status", status in (None, "ok"), status, "ok")

    if max_tris is not None:
        tris = _first(topo, ("tris",))
        if tris is None:
            tris = _first(result, ("tris",))
        tris_value = _number(tris)
        ok = tris_value is not None and tris_value <= float(max_tris)
        _add(checks, "tris", ok, tris, max_tris)

    if max_p95_pct is not None:
        p95 = _first(
            geo,
            ("p95_sym_pct_diag", "p95_pct_diag", "p95_pct", "p95"),
        )
        if p95 is None:
            p95 = _first(
                result,
                ("p95_sym_pct_diag", "p95_pct_diag", "p95_pct", "p95"),
            )
        p95_value = _number(p95)
        ok = p95_value is not None and p95_value <= float(max_p95_pct)
        _add(checks, "p95_pct_diag", ok, p95, max_p95_pct)

    if max_pieces is not None:
        pieces = _first(topo, ("components", "pieces"))
        if pieces is None:
            pieces = _first(result, ("components", "pieces"))
        pieces_value = _number(pieces)
        ok = pieces_value is not None and pieces_value <= float(max_pieces)
        _add(checks, "pieces", ok, pieces, max_pieces)

    if require_manifold:
        edges = _first(topo, ("nonmanifold_edges", "nm_edges"))
        if edges is None:
            edges = _first(result, ("nonmanifold_edges", "nm_edges"))
        edges_value = _number(edges)
        _add(checks, "manifold_edges", edges_value == 0.0, edges, 0)

        verts = _first(topo, ("nonmanifold_verts", "nm_verts"))
        if verts is None:
            verts = _first(result, ("nonmanifold_verts", "nm_verts"))
        verts_value = _number(verts)
        _add(checks, "manifold_verts", verts_value == 0.0, verts, 0)

    verdict = "PASS" if all(check["ok"] for check in checks) else "FAIL"
    return {"verdict": verdict, "checks": checks}
