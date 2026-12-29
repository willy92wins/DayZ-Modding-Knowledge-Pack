#!/usr/bin/env python3
"""Fixtures of known convention for scripts/normal_convention.py.

Synthetic height fields encoded as DirectX (Y-) and as OpenGL (Y+) normal maps, with an albedo
built from the same heights. Generated in the test, so no third-party texture ships with the
Pack. Needs numpy and Pillow; without them the module skips (the CI runner installs pytest only).

Run: python -m pytest skills/dayz-texture-pipeline/tests -q
"""
import json
import math
import sys
import struct
import warnings
from fractions import Fraction
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import normal_convention as nc  # noqa: E402

SIZE = 96


def _height() -> "np.ndarray":
    """Deterministic pits: no random generator, so the fixture is the same on every numpy."""
    rows, cols = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    h = np.zeros((SIZE, SIZE))
    for i in range(36):
        cy = (i * 37 % 89) + 4.0
        cx = (i * 53 % 83) + 6.0
        sigma = 2.5 + (i % 4)
        h -= np.exp(-((rows - cy) ** 2 + (cols - cx) ** 2) / (2.0 * sigma ** 2))
    return h


def _encode(dh_dcol: "np.ndarray", dh_drow: "np.ndarray", convention: str, k: float = 4.0) -> "Image.Image":
    nx = -k * dh_dcol
    # DirectX: +Y points down the rows; OpenGL: +Y points up, so the row slope keeps its sign.
    ny = -k * dh_drow if convention == "DirectX" else k * dh_drow
    nz = np.ones_like(nx)
    length = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2)
    rgb = np.stack([nx / length, ny / length, nz / length], axis=-1)
    return Image.fromarray(np.round((rgb + 1.0) * 0.5 * 255.0).astype(np.uint8), "RGB")


def _normal_map(h: "np.ndarray", convention: str) -> "Image.Image":
    return _encode(np.gradient(h, axis=1), np.gradient(h, axis=0), convention)


def _grey(g: "np.ndarray") -> "Image.Image":
    return Image.fromarray(np.round(np.stack([g * 0.9, g, g * 0.8], axis=-1) * 255.0).astype(np.uint8), "RGB")


def _albedo(h: "np.ndarray") -> "Image.Image":
    return _grey(0.25 + 0.6 * (h - h.min()) / (h.max() - h.min()))     # hollows darker


def _ribs(size: int = 128):
    """Ribs whose amplitude grows down the image: across a hollow the surface curves one way
    along x and the other way along y (the counter-example of R21 round 1, analytic slopes)."""
    rows, cols = np.mgrid[0:size, 0:size].astype(np.float64)
    omega = 2.0 * np.pi * 3 / size
    beta = 4.0 / (size - 1)
    amplitude = np.exp(4.0 * (rows / (size - 1) - 0.5))
    h = np.cos(omega * cols) * amplitude
    dh_dcol = -omega * np.sin(omega * cols) * amplitude
    dh_drow = beta * np.cos(omega * cols) * amplitude
    return h, dh_dcol, dh_drow


@pytest.fixture(scope="module")
def maps():
    h = _height()
    rows, cols = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    return {
        "DirectX": _normal_map(h, "DirectX"),
        "OpenGL": _normal_map(h, "OpenGL"),
        "albedo": _albedo(h),
        "flat_albedo": Image.new("RGB", (SIZE, SIZE), (140, 140, 140)),
        # a pattern with no relation to the heights: finite, weak correlations
        "weak_albedo": _grey(0.5 + 0.3 * np.sin(1.7 * cols + 2.3 * rows)),
    }


@pytest.mark.parametrize("convention", ["DirectX", "OpenGL"])
def test_known_convention_is_read_back(maps, convention):
    result = nc.detect(maps[convention], maps["albedo"])
    assert result["verdict"] == convention, result
    assert result["albedo_verdict"] == convention and result["curl_verdict"] == convention, result
    # the red channel calibrates: across a pit d(nx)/dx falls where the albedo is dark.
    # Both readings are strong on this fixture (about 0.75); a green derivative taken along the
    # wrong axis still keeps the sign here but drops to about 0.14, so the bound is 0.5.
    assert result["corr_red"] < -0.5, result
    assert abs(result["corr_green"]) > 0.5, result
    assert result["pixels_with_detail"] > SIZE * SIZE // 10


@pytest.mark.parametrize("convention", ["DirectX", "OpenGL"])
def test_dark_ridges_instead_of_dark_hollows_keep_the_verdict(maps, convention):
    # the red channel calibrates the sign: an albedo darker on the ridges flips both correlations
    inverted = Image.fromarray(255 - np.asarray(maps["albedo"]), "RGB")
    result = nc.detect(maps[convention], inverted)
    assert result["verdict"] == convention, result
    assert result["corr_red"] > 0.1, result


@pytest.mark.parametrize("convention", ["DirectX", "OpenGL"])
def test_opposite_curvatures_make_the_albedo_reading_lie_and_the_verdict_abstain(convention):
    h, dh_dcol, dh_drow = _ribs()
    result = nc.detect(_encode(dh_dcol, dh_drow, convention), _albedo(h))
    wrong = "OpenGL" if convention == "DirectX" else "DirectX"
    # the albedo reading alone is wrong here, with strong correlations ...
    assert result["albedo_verdict"] == wrong, result
    assert abs(result["corr_red"]) > 0.5 and abs(result["corr_green"]) > 0.3, result
    # ... the curl reading is right, and the two disagreeing is never a verdict
    assert result["curl_verdict"] == convention, result
    assert result["verdict"] == "INCONCLUSIVE", result


@pytest.mark.parametrize("convention", ["DirectX", "OpenGL"])
def test_a_sum_of_x_and_y_profiles_leaves_the_curl_reading_without_signal(convention):
    # h = f(col) + g(row) has no mixed derivative, so both curl residuals are equal noise
    rows, cols = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    omega = 2.0 * np.pi * 4 / SIZE
    h = np.cos(omega * cols) + np.cos(omega * rows)
    result = nc.detect(_normal_map(h, convention), _albedo(h))
    assert result["albedo_verdict"] == convention, result
    assert result["curl_verdict"] == "INCONCLUSIVE", result
    assert result["verdict"] == "INCONCLUSIVE", result


@pytest.mark.parametrize("convention", ["DirectX", "OpenGL"])
def test_one_weak_channel_is_enough_to_abstain(maps, convention):
    # red weak, green strong: on the pits |red| 0.745 < |green| 0.775
    result = nc.detect(maps[convention], maps["albedo"], min_corr=0.76)
    assert abs(result["corr_red"]) < 0.76 <= abs(result["corr_green"]), result
    assert result["albedo_verdict"] == "INCONCLUSIVE" and result["verdict"] == "INCONCLUSIVE", result
    # green weak, red strong: on the ribs |red| 0.807 > |green| 0.677
    h, dh_dcol, dh_drow = _ribs()
    result = nc.detect(_encode(dh_dcol, dh_drow, convention), _albedo(h), min_corr=0.74)
    assert abs(result["corr_green"]) < 0.74 <= abs(result["corr_red"]), result
    assert result["albedo_verdict"] == "INCONCLUSIVE", result


def test_weak_albedo_correlations_are_inconclusive(maps):
    result = nc.detect(maps["DirectX"], maps["weak_albedo"])
    assert math.isfinite(result["corr_red"]) and math.isfinite(result["corr_green"]), result
    assert max(abs(result["corr_red"]), abs(result["corr_green"])) < nc.MIN_CORR, result
    assert result["albedo_verdict"] == "INCONCLUSIVE", result
    assert result["verdict"] == "INCONCLUSIVE", result


def test_flat_albedo_is_inconclusive_not_directx(maps):
    # no hollow signal: both correlations are undefined. The contributed script read NaN as DirectX.
    result = nc.detect(maps["OpenGL"], maps["flat_albedo"])
    assert result["verdict"] == "INCONCLUSIVE", result
    assert not math.isfinite(result["corr_green"])
    assert result["curl_verdict"] == "OpenGL", result


def test_inverting_green_only_negates_the_green_correlation(maps):
    # why an inverted-green run is no control: it cannot disagree with the original reading
    arr = np.asarray(maps["DirectX"]).copy()
    arr[:, :, 1] = 255 - arr[:, :, 1]
    flipped = nc.detect(Image.fromarray(arr, "RGB"), maps["albedo"])
    original = nc.detect(maps["DirectX"], maps["albedo"])
    assert flipped["corr_green"] == pytest.approx(-original["corr_green"], abs=0.02)
    assert flipped["corr_red"] == pytest.approx(original["corr_red"], abs=1e-12)
    assert flipped["curl_residual_directx"] == pytest.approx(original["curl_residual_opengl"], rel=0.05)


def _strict_json(text):
    def refuse(token):
        raise ValueError("non-JSON number %s" % token)
    return json.loads(text, parse_constant=refuse)


def test_cli_exit_codes_and_json(maps, tmp_path, capsys):
    paths = {}
    for name in ("DirectX", "OpenGL", "albedo", "flat_albedo"):
        paths[name] = tmp_path / ("%s.png" % name)
        maps[name].save(paths[name])
    small = tmp_path / "small.png"
    maps["albedo"].resize((SIZE // 2, SIZE // 2)).save(small)

    for convention in ("DirectX", "OpenGL"):
        code = nc.main(["--normal", str(paths[convention]), "--albedo", str(paths["albedo"]), "--json"])
        out = _strict_json(capsys.readouterr().out)
        assert code == 0 and out["verdict"] == convention, out

    code = nc.main(["--normal", str(paths["DirectX"]), "--albedo", str(paths["flat_albedo"]), "--json"])
    out = _strict_json(capsys.readouterr().out)       # undefined numbers are null, never NaN
    assert code == 2 and out["verdict"] == "INCONCLUSIVE" and out["corr_red"] is None, out
    assert nc.main(["--normal", str(paths["DirectX"]), "--albedo", str(paths["flat_albedo"])]) == 2
    assert "INCONCLUSIVE" in capsys.readouterr().out
    # --min-corr reaches the albedo reading: one weak channel makes the CLI abstain
    assert nc.main(["--normal", str(paths["DirectX"]), "--albedo", str(paths["albedo"]), "--min-corr", "0.76"]) == 2
    assert "INCONCLUSIVE" in capsys.readouterr().out
    assert nc.main(["--normal", str(paths["DirectX"]), "--albedo", str(small)]) == 1
    assert "differ in size" in capsys.readouterr().err


@pytest.mark.parametrize("convention", ["DirectX", "OpenGL"])
def test_the_curl_floor_compares_the_residual_difference(maps, convention):
    r = nc.detect(maps[convention], maps["albedo"])
    assert r["curl_verdict"] == convention
    d = abs(r["curl_residual_directx"] - r["curl_residual_opengl"])
    raised = nc.detect(maps[convention], maps["albedo"], curl_floor=d + 1e-9)
    assert raised["curl_verdict"] == "INCONCLUSIVE", raised
    assert raised["verdict"] == "INCONCLUSIVE", raised
    lowered = nc.detect(maps[convention], maps["albedo"], curl_floor=d - 1e-9)
    assert lowered["curl_verdict"] == convention, lowered
    # a difference exactly equal to the floor is noise too (receptor addition: kills <= -> <)
    at = nc.detect(maps[convention], maps["albedo"], curl_floor=d)
    assert at["curl_verdict"] == "INCONCLUSIVE", at


def test_residuals_within_one_quantization_step_are_inconclusive():
    # smooth single-period field: the residuals sit half an 8-bit step apart (0 and 1/255),
    # under the floor (2/255), so the ratio test alone would name DirectX but the floor abstains
    rows, cols = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    omega = 2.0 * np.pi / SIZE
    h = 0.3 * np.cos(omega * cols) * np.cos(omega * rows)
    result = nc.detect(
        _encode(np.gradient(h, axis=1), np.gradient(h, axis=0), "DirectX"),
        _albedo(h),
    )
    rd = result["curl_residual_directx"]
    rg = result["curl_residual_opengl"]
    assert min(rd, rg) < nc.CURL_RATIO * max(rd, rg), result
    assert abs(rd - rg) <= nc.CURL_FLOOR, result
    assert result["curl_verdict"] == "INCONCLUSIVE", result


def test_json_reports_the_curl_floor(maps, tmp_path, capsys):
    normal_path = tmp_path / "normal.png"
    albedo_path = tmp_path / "albedo.png"
    maps["DirectX"].save(normal_path)
    maps["albedo"].save(albedo_path)
    nc.main(["--normal", str(normal_path), "--albedo", str(albedo_path), "--json"])
    out = _strict_json(capsys.readouterr().out)
    assert out["curl_floor"] == pytest.approx(2.0 / 255.0)


def test_a_difference_of_exactly_one_step_is_noise():
    # the residual medians of vanilla vineyardfence_wires_nohq (product test, 2026-10-04): 4/255 and
    # 2/255 as computed. Their difference is one step plus a few ulps, so a bare <= let it through.
    rd, rg = 0.015686274509803977, 0.007843137254901933
    assert abs(rd - rg) > nc.CURL_FLOOR
    assert nc._curl_verdict(rd, rg, nc.CURL_RATIO, nc.CURL_FLOOR) == "INCONCLUSIVE"
    # one and a half steps apart is signal
    assert nc._curl_verdict(rd + 1.0 / 255.0, rg, nc.CURL_RATIO, nc.CURL_FLOOR) == "OpenGL"
    assert nc._curl_verdict(rg, rd + 1.0 / 255.0, nc.CURL_RATIO, nc.CURL_FLOOR) == "DirectX"


def _split_curl(base, k=1):
    """Pits encoded in `base`; the last k block-columns (16 px each on the 6x6 grid of a 96-px map) in the
    other convention, with a flat albedo there: only the curl reading splits across the blocks."""
    other = "OpenGL" if base == "DirectX" else "DirectX"
    h = _height()
    n = np.asarray(_normal_map(h, base)).copy()
    n[:, SIZE - 16 * k:] = np.asarray(_normal_map(h, other))[:, SIZE - 16 * k:]
    a = np.asarray(_albedo(h)).copy()
    a[:, SIZE - 16 * k:] = 140
    return Image.fromarray(n, "RGB"), Image.fromarray(a, "RGB")


def _split_albedo(base, k):
    """Pits on the left, ribs on the last k block-columns, all encoded in `base`: the curl reading is right
    everywhere, the albedo reading is wrong on the ribs, so only the albedo reading splits."""
    h = _height()
    rh, rdx, rdy = _ribs(SIZE)
    dhc, dhr = np.gradient(h, axis=1), np.gradient(h, axis=0)
    w = 16 * k
    dhc[:, SIZE - w:] = rdx[:, SIZE - w:]
    dhr[:, SIZE - w:] = rdy[:, SIZE - w:]
    a = np.asarray(_albedo(h)).copy()
    a[:, SIZE - w:] = np.asarray(_albedo(rh))[:, SIZE - w:]
    return _encode(dhc, dhr, base), Image.fromarray(a, "RGB")


def test_block_edges_round_to_the_nearest_pixel():
    assert nc._block_edges(1024, 6) == [0, 171, 341, 512, 683, 853, 1024]
    assert nc._block_edges(96, 6) == [0, 16, 32, 48, 64, 80, 96]


def test_stable_needs_one_agreeing_block_and_bounds_the_opposed_share():
    F = Fraction
    # an exactly full third of opposed blocks still passes, one more is too much
    assert nc._stable(2, 1, F(1, 3)) is True
    assert nc._stable(1, 1, F(1, 3)) is False
    assert nc._stable(9, 1, F(1, 10)) is True
    assert nc._stable(8, 1, F(1, 10)) is False
    # no agreeing block, no stability, even with nothing opposed
    assert nc._stable(0, 0, F(1, 3)) is False
    assert nc._stable(1, 0, F(1, 10)) is True


def test_every_block_gets_the_thresholds_of_the_whole_map(maps):
    # receptor addition: min_corr, the curl ratio and the curl floor reach each block's reading.
    # A threshold no block can clear silences that reading in every block.
    nrm = np.asarray(maps["DirectX"]).astype(np.float64) / 255.0 * 2.0 - 1.0
    nx, ny, nz = nrm[:, :, 0], nrm[:, :, 1], nrm[:, :, 2]
    albedo = nc._albedo_fields(nx, ny, maps["albedo"], nc.BLUR_RADIUS, nc.DETAIL_MIN, nc.LUMA_MIN)
    curl = nc._curl_fields(nx, ny, nz, nc.DETAIL_MIN)

    def counts(min_corr=nc.MIN_CORR, ratio=nc.CURL_RATIO, floor=nc.CURL_FLOOR):
        return nc._block_counts(albedo, curl, nx.shape, "DirectX", 6, min_corr, ratio, floor)

    assert counts() == {"albedo": [36, 0], "curl": [36, 0]}
    assert counts(min_corr=2.0)["albedo"] == [0, 0]
    assert counts(floor=1.0)["curl"] == [0, 0]
    assert counts(ratio=0.0)["curl"] == [0, 0]


@pytest.mark.parametrize("convention", ["DirectX", "OpenGL"])
def test_known_convention_is_stable_across_the_blocks(maps, convention):
    r = nc.detect(maps[convention], maps["albedo"])
    assert r["verdict"] == convention
    assert r["block_grid"] == 6
    assert r["curl_blocks_agree"] == 36 and r["curl_blocks_opposed"] == 0, r
    assert r["albedo_blocks_agree"] == 36 and r["albedo_blocks_opposed"] == 0, r
    assert r["blocks_stable"] is True


@pytest.mark.parametrize("base", ["DirectX", "OpenGL"])
def test_one_block_column_in_the_other_convention_abstains(base):
    n, a = _split_curl(base)
    r = nc.detect(n, a)
    # the global readings still name the base convention ...
    assert r["albedo_verdict"] == base and r["curl_verdict"] == base, r
    # ... but one block-column of six in the other convention is 1/6, over the 1/10 curl bound
    assert r["curl_blocks_agree"] == 30 and r["curl_blocks_opposed"] == 6, r
    assert r["blocks_stable"] is False
    assert r["verdict"] == "INCONCLUSIVE"
    # with a single block there is nothing to compare against, so the check passes by default
    r1 = nc.detect(n, a, block_grid=1)
    assert r1["verdict"] == base
    assert (r1["curl_blocks_agree"], r1["curl_blocks_opposed"],
            r1["albedo_blocks_agree"], r1["albedo_blocks_opposed"]) == (1, 0, 1, 0), r1


@pytest.mark.parametrize("base", ["DirectX", "OpenGL"])
@pytest.mark.parametrize("k, expected, opposed", [(1, "candidate", 6), (2, "candidate", 12), (3, "INCONCLUSIVE", 18)])
def test_the_albedo_reading_tolerates_a_third_of_the_blocks(base, k, expected, opposed):
    n, a = _split_albedo(base, k)
    r = nc.detect(n, a)
    want = base if expected == "candidate" else "INCONCLUSIVE"
    assert r["verdict"] == want, r
    assert r["albedo_blocks_opposed"] == opposed, r
    assert r["albedo_blocks_agree"] == 36 - opposed, r
    # the curl reading is right everywhere on this fixture
    assert r["curl_blocks_opposed"] == 0, r


def test_inverting_green_mirrors_the_block_counts(maps):
    arr = np.asarray(maps["DirectX"]).copy()
    arr[:, :, 1] = 255 - arr[:, :, 1]
    flipped = nc.detect(Image.fromarray(arr, "RGB"), maps["albedo"])
    original = nc.detect(maps["DirectX"], maps["albedo"])
    assert flipped["verdict"] == "OpenGL"
    assert (flipped["curl_blocks_agree"], flipped["curl_blocks_opposed"]) == \
           (original["curl_blocks_agree"], original["curl_blocks_opposed"]), flipped
    assert (flipped["albedo_blocks_agree"], flipped["albedo_blocks_opposed"]) == \
           (original["albedo_blocks_agree"], original["albedo_blocks_opposed"]), flipped
    n, a = _split_curl("DirectX")
    arr = np.asarray(n).copy()
    arr[:, :, 1] = 255 - arr[:, :, 1]
    inverted = nc.detect(Image.fromarray(arr, "RGB"), a)
    assert inverted["verdict"] == "INCONCLUSIVE"
    assert inverted["curl_verdict"] == "OpenGL"
    assert inverted["curl_blocks_agree"] == 30 and inverted["curl_blocks_opposed"] == 6, inverted


def test_json_reports_the_block_counts(maps, tmp_path, capsys):
    n, a = _split_curl("DirectX")
    normal_path = tmp_path / "normal.png"
    albedo_path = tmp_path / "albedo.png"
    n.save(normal_path)
    a.save(albedo_path)
    code = nc.main(["--normal", str(normal_path), "--albedo", str(albedo_path), "--json"])
    out = _strict_json(capsys.readouterr().out)
    assert code == 2
    assert out["verdict"] == "INCONCLUSIVE"
    assert out["curl_blocks_opposed"] == 6
    assert out["blocks_stable"] is False
    assert out["block_grid"] == 6
    assert out["block_curl_max_opposed"] == pytest.approx(0.1)
    assert out["block_albedo_max_opposed"] == pytest.approx(1 / 3)
    # an undefined albedo reading reports no counts and no stability
    maps["OpenGL"].save(normal_path)
    maps["flat_albedo"].save(albedo_path)
    nc.main(["--normal", str(normal_path), "--albedo", str(albedo_path), "--json"])
    out = _strict_json(capsys.readouterr().out)
    assert out["verdict"] == "INCONCLUSIVE"
    assert out["blocks_stable"] is None
    for key in ("curl_blocks_agree", "curl_blocks_opposed", "albedo_blocks_agree", "albedo_blocks_opposed"):
        assert out[key] is None


def _invert_green(img):
    arr = np.asarray(img).copy()
    arr[:, :, 1] = 255 - arr[:, :, 1]
    return Image.fromarray(arr, "RGB")


@pytest.mark.parametrize("case", ["pits", "split_curl", "split_albedo"])
def test_inverting_green_is_exactly_antisymmetric(maps, case):
    # review v3 round 1: with a decoding that only negates up to a few ulps, a tie in the ratio test could
    # give a candidate in one copy only. (2c - 255) / 255 negates exactly, so every number flips exactly.
    if case == "pits":
        n, a = maps["DirectX"], maps["albedo"]
    elif case == "split_curl":
        n, a = _split_curl("DirectX")
    else:
        n, a = _split_albedo("DirectX", 3)
    original, flipped = nc.detect(n, a), nc.detect(_invert_green(n), a)
    assert flipped["corr_green"] == -original["corr_green"]
    assert flipped["corr_red"] == original["corr_red"]
    assert flipped["curl_residual_directx"] == original["curl_residual_opengl"]
    assert flipped["curl_residual_opengl"] == original["curl_residual_directx"]
    swap = {"DirectX": "OpenGL", "OpenGL": "DirectX", "INCONCLUSIVE": "INCONCLUSIVE"}
    assert flipped["verdict"] == swap[original["verdict"]], (original, flipped)
    for key in ("curl_blocks_agree", "curl_blocks_opposed", "albedo_blocks_agree", "albedo_blocks_opposed",
                "blocks_stable"):
        assert flipped[key] == original[key], key


def test_blocks_partition_the_map_and_reuse_the_whole_map_fields(maps, monkeypatch):
    # review v3 round 1: windows that drop a row or a column, or blocks read with other masks, passed the
    # count-based tests. Record every reading: the first is the whole map, then one per block.
    calls = {"albedo": [], "curl": []}
    real_albedo, real_curl = nc._albedo_reading, nc._curl_reading

    def spy_albedo(fields, window, min_corr):
        calls["albedo"].append((fields, window, (min_corr,)))
        return real_albedo(fields, window, min_corr)

    def spy_curl(fields, window, curl_ratio, curl_floor):
        calls["curl"].append((fields, window, (curl_ratio, curl_floor)))
        return real_curl(fields, window, curl_ratio, curl_floor)

    monkeypatch.setattr(nc, "_albedo_reading", spy_albedo)
    monkeypatch.setattr(nc, "_curl_reading", spy_curl)
    result = nc.detect(maps["DirectX"], maps["albedo"])
    assert result["verdict"] == "DirectX", result
    for name in ("albedo", "curl"):
        (fields, window, thresholds), blocks = calls[name][0], calls[name][1:]
        assert window == (slice(None), slice(None)), name
        assert len(blocks) == nc.BLOCK_GRID ** 2, name
        cover = np.zeros((SIZE, SIZE), dtype=int)
        for block_fields, block_window, block_thresholds in blocks:
            assert block_fields is fields, name            # the whole map's derivatives and masks, unchanged
            assert block_thresholds == thresholds, name
            cover[block_window] += 1
        assert (cover == 1).all(), name                    # every pixel in exactly one block


def _faint_half(base):
    """Pits encoded in `base` on the left half; on the right half (three block-columns) a faint relief in the
    other convention whose decoded |nx| + |ny| never exceeds 10/255, below DETAIL_MIN, so it lies outside both
    masks, with an albedo dark in its hollows: it would vote the other convention if a mask were ignored."""
    other = "OpenGL" if base == "DirectX" else "DirectX"
    h = _height()
    n = np.asarray(_normal_map(h, base)).copy()
    a = np.asarray(_albedo(h)).copy()
    rows, cols = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    omega = 2.0 * np.pi / 8
    faint = np.cos(omega * cols) * np.cos(omega * rows)
    half = SIZE // 2
    n[:, half:] = np.asarray(_encode(np.gradient(faint, axis=1), np.gradient(faint, axis=0), other, k=0.04))[:, half:]
    a[:, half:] = np.asarray(_albedo(faint))[:, half:]
    return Image.fromarray(n, "RGB"), Image.fromarray(a, "RGB")


@pytest.mark.parametrize("base", ["DirectX", "OpenGL"])
def test_relief_outside_the_masks_does_not_vote(base):
    # review v3 round 2 (R3, P3): a reader that ignores its mask, in the blocks or on the whole map, passed the
    # tests. Here the right half carries the other convention below DETAIL_MIN: only masked pixels may count.
    n, a = _faint_half(base)
    nrm = np.asarray(n).astype(np.int64)
    alb = np.asarray(a).astype(np.float64) / 255.0
    tilt = (np.abs(2 * nrm[:, :, 0] - 255) + np.abs(2 * nrm[:, :, 1] - 255)) / 255.0
    luma = 0.2126 * alb[:, :, 0] + 0.7152 * alb[:, :, 1] + 0.0722 * alb[:, :, 2]
    assert tilt[:, SIZE // 2:].max() <= nc.DETAIL_MIN            # the faint half is outside the detail mask
    result = nc.detect(n, a)
    assert result["pixels_with_detail"] == int(((tilt > nc.DETAIL_MIN) & (luma > nc.LUMA_MIN)).sum()), result
    assert result["verdict"] == base, result
    assert (result["curl_blocks_agree"], result["curl_blocks_opposed"]) == (18, 0), result
    assert (result["albedo_blocks_agree"], result["albedo_blocks_opposed"]) == (18, 0), result
    assert result["blocks_stable"] is True, result


def _ref_corr(a, b, mask):
    a, b = a[mask], b[mask]
    a = a - a.mean()
    b = b - b.mean()
    denom = math.sqrt(float((a * a).sum()) * float((b * b).sum()))
    if denom == 0.0:
        return float("nan")
    return float((a * b).sum() / denom)


def _ref_albedo_fields(nx, ny, albedo_img, blur_radius, detail_min, luma_min):
    alb_rgb = albedo_img.convert("RGB")
    alb = np.asarray(alb_rgb).astype(np.float64) / 255.0
    luma = 0.2126 * alb[:, :, 0] + 0.7152 * alb[:, :, 1] + 0.0722 * alb[:, :, 2]
    smooth = np.asarray(alb_rgb.convert("L").filter(nc.ImageFilter.GaussianBlur(blur_radius))).astype(np.float64) / 255.0
    hollow = smooth - luma
    dnx_dx = np.gradient(nx, axis=1)
    dny_dy = np.gradient(ny, axis=0)
    mask = ((np.abs(nx) + np.abs(ny)) > detail_min) & (luma > luma_min)
    return dnx_dx, dny_dy, hollow, mask


def _ref_curl_fields(nx, ny, nz, detail_min):
    nz = np.clip(nz, nc.NZ_MIN, None)
    p = -nx / nz
    q = ny / nz
    dp_drow = np.gradient(p, axis=0)
    dq_dcol = np.gradient(q, axis=1)
    mask = (np.abs(nx) + np.abs(ny)) > detail_min
    return np.abs(dp_drow + dq_dcol), np.abs(dp_drow - dq_dcol), mask


def _ref_albedo_reading(fields, window, min_corr):
    dnx_dx, dny_dy, hollow, mask = fields
    m = mask[window]
    red = _ref_corr(dnx_dx[window], hollow[window], m) if m.any() else float("nan")
    green = _ref_corr(dny_dy[window], hollow[window], m) if m.any() else float("nan")
    return {"verdict": nc._albedo_verdict(red, green, min_corr), "corr_red": red, "corr_green": green,
            "pixels": int(m.sum())}


def _ref_curl_reading(fields, window, curl_ratio, curl_floor):
    res_dx, res_gl, mask = fields
    m = mask[window]
    if not m.any():
        return {"verdict": nc.INCONCLUSIVE, "residual_directx": float("nan"), "residual_opengl": float("nan")}
    res_opengl = float(np.median(res_gl[window][m]))
    res_directx = float(np.median(res_dx[window][m]))
    verdict = nc._curl_verdict(res_directx, res_opengl, curl_ratio, curl_floor)
    return {"verdict": verdict, "residual_directx": res_directx, "residual_opengl": res_opengl}


def _reference_detect(normal_img, albedo_img, **kwargs):
    saved = (nc._albedo_fields, nc._curl_fields, nc._corr, nc._curl_reading)
    nc._albedo_fields, nc._curl_fields, nc._corr, nc._curl_reading = (
        _ref_albedo_fields, _ref_curl_fields, _ref_corr, _ref_curl_reading)
    try:
        return nc.detect(normal_img, albedo_img, **kwargs)
    finally:
        nc._albedo_fields, nc._curl_fields, nc._corr, nc._curl_reading = saved


def _json_text(result):
    return json.dumps(nc._json_safe(result), sort_keys=True, allow_nan=False)


def _assert_bits_equal(actual, expected):
    assert actual.dtype == expected.dtype
    assert actual.shape == expected.shape
    assert actual.tobytes() == expected.tobytes()


def _random_pair(rows, cols, seed):
    rng = np.random.default_rng(seed)
    normal = Image.fromarray(rng.integers(0, 256, (rows, cols, 3), dtype=np.uint8), "RGB")
    albedo = Image.fromarray(rng.integers(0, 256, (rows, cols, 3), dtype=np.uint8), "RGB")
    return normal, albedo


def test_optimized_fields_match_reference_bits_and_leave_inputs_alone(maps):
    nrm = np.asarray(maps["DirectX"]).astype(np.float64)
    nx = (2.0 * nrm[:, :, 0] - 255.0) / 255.0
    ny = (2.0 * nrm[:, :, 1] - 255.0) / 255.0
    nz = (2.0 * nrm[:, :, 2] - 255.0) / 255.0
    before = (nx.tobytes(), ny.tobytes(), nz.tobytes())
    albedo_before = np.asarray(maps["albedo"]).tobytes()
    got_a = nc._albedo_fields(nx, ny, maps["albedo"], nc.BLUR_RADIUS, nc.DETAIL_MIN, nc.LUMA_MIN)
    exp_a = _ref_albedo_fields(nx, ny, maps["albedo"], nc.BLUR_RADIUS, nc.DETAIL_MIN, nc.LUMA_MIN)
    for got, exp in zip(got_a, exp_a):
        _assert_bits_equal(got, exp)
    got_c = nc._curl_fields(nx, ny, nz, nc.DETAIL_MIN)
    exp_c = _ref_curl_fields(nx, ny, nz, nc.DETAIL_MIN)
    for got, exp in zip(got_c, exp_c):
        _assert_bits_equal(got, exp)
    assert (nx.tobytes(), ny.tobytes(), nz.tobytes()) == before
    assert np.asarray(maps["albedo"]).tobytes() == albedo_before


def test_detect_json_matches_reference_for_pits_flat_and_random(maps):
    rand_normal, rand_albedo = _random_pair(SIZE, SIZE, 20261227)
    flat_normal = Image.new("RGB", (SIZE, SIZE), (128, 128, 255))
    flat_albedo = Image.new("RGB", (SIZE, SIZE), (140, 140, 140))
    cases = [
        (maps["DirectX"], maps["albedo"]),
        (maps["OpenGL"], maps["albedo"]),
        (maps["DirectX"], maps["flat_albedo"]),
        (flat_normal, flat_albedo),
        (rand_normal, rand_albedo),
    ]
    for normal_img, albedo_img in cases:
        assert _json_text(nc.detect(normal_img, albedo_img)) == _json_text(
            _reference_detect(normal_img, albedo_img))


def test_boundary_shapes_and_sparse_masks_match_reference():
    for rows, cols, seed in ((7, 11, 31), (SIZE + 1, SIZE - 1, 32), (65, 33, 33)):
        normal_img, albedo_img = _random_pair(rows, cols, seed)
        assert _json_text(nc.detect(normal_img, albedo_img)) == _json_text(
            _reference_detect(normal_img, albedo_img))

    rng = np.random.default_rng(20261228)
    shape = (13, 17)
    dnx_dx = rng.standard_normal(shape)
    dny_dy = rng.standard_normal(shape)
    hollow = rng.standard_normal(shape)
    res_dx = np.abs(rng.standard_normal(shape))
    res_gl = np.abs(rng.standard_normal(shape))
    mask = np.zeros(shape, dtype=bool)
    mask[1, 2] = mask[5, 7] = mask[12, 16] = True
    albedo_fields = (dnx_dx, dny_dy, hollow, mask)
    curl_fields = (res_dx, res_gl, mask)
    for window in ((slice(0, 1), slice(0, 1)), (slice(2, 9), slice(4, 15)), (slice(None), slice(None))):
        assert _json_text(nc._albedo_reading(albedo_fields, window, nc.MIN_CORR)) == _json_text(
            _ref_albedo_reading(albedo_fields, window, nc.MIN_CORR))
        assert _json_text(nc._curl_reading(curl_fields, window, nc.CURL_RATIO, nc.CURL_FLOOR)) == _json_text(
            _ref_curl_reading(curl_fields, window, nc.CURL_RATIO, nc.CURL_FLOOR))


class _NoInPlace(np.ndarray):
    def __isub__(self, other):
        raise AssertionError("in-place center used on a subclass")


def test_corr_guards_fall_back_without_mutating_inputs():
    rng = np.random.default_rng(20261229)
    a = rng.standard_normal((17, 13))
    b = rng.standard_normal((17, 13))
    mask = rng.random((17, 13)) > 0.7
    a0, b0, m0 = a.tobytes(), b.tobytes(), mask.tobytes()
    got = nc._corr(a, b, mask)
    exp = _ref_corr(a, b, mask)
    assert np.float64(got).tobytes() == np.float64(exp).tobytes()
    assert (a.tobytes(), b.tobytes(), mask.tobytes()) == (a0, b0, m0)
    expected_slice = _ref_corr(a, b, slice(2, 9))
    assert np.float64(nc._corr(a, b, slice(2, 9))).tobytes() == np.float64(expected_slice).tobytes()
    assert (a.tobytes(), b.tobytes()) == (a0, b0)
    a1 = rng.standard_normal(23)
    b1 = rng.standard_normal(23)
    list_mask = [i % 3 == 0 for i in range(23)]
    a10, b10 = a1.tobytes(), b1.tobytes()
    assert np.float64(nc._corr(a1, b1, list_mask)).tobytes() == np.float64(_ref_corr(a1, b1, list_mask)).tobytes()
    assert (a1.tobytes(), b1.tobytes()) == (a10, b10)
    a32 = a.astype(np.float32)
    b32 = b.astype(np.float32)
    a320, b320 = a32.tobytes(), b32.tobytes()
    assert np.float64(nc._corr(a32, b32, mask)).tobytes() == np.float64(_ref_corr(a32, b32, mask)).tobytes()
    assert (a32.tobytes(), b32.tobytes()) == (a320, b320)
    sub_a = a.view(_NoInPlace)
    sub_b = b.view(_NoInPlace)
    sub_a0, sub_b0 = sub_a.tobytes(), sub_b.tobytes()
    assert np.float64(nc._corr(sub_a, sub_b, mask)).tobytes() == np.float64(_ref_corr(sub_a, sub_b, mask)).tobytes()
    assert (sub_a.tobytes(), sub_b.tobytes()) == (sub_a0, sub_b0)


def test_curl_median_does_not_mutate_inputs_and_matches_reference():
    rng = np.random.default_rng(20261230)
    shape = (SIZE, SIZE)
    res_dx = np.abs(rng.standard_normal(shape))
    res_gl = np.abs(rng.standard_normal(shape))
    mask = rng.random(shape) > 0.8
    fields = (res_dx, res_gl, mask)
    before = (res_dx.tobytes(), res_gl.tobytes(), mask.tobytes())
    for window in ((slice(None), slice(None)), (slice(5, 70), slice(10, 90))):
        got = nc._curl_reading(fields, window, nc.CURL_RATIO, nc.CURL_FLOOR)
        assert (res_dx.tobytes(), res_gl.tobytes(), mask.tobytes()) == before
        exp = _ref_curl_reading(fields, window, nc.CURL_RATIO, nc.CURL_FLOOR)
        assert _json_text(got) == _json_text(exp)


def test_curl_median_guard_and_order(monkeypatch):
    rng = np.random.default_rng(20261231)
    shape = (9, 11)
    mask = rng.random(shape) > 0.5
    exact = rng.standard_normal(shape)
    other = exact.astype(np.float32)
    calls = []
    real_median = np.median

    def spy(a, *args, **kwargs):
        calls.append(kwargs.get("overwrite_input", False))
        return real_median(a, *args, **kwargs)

    monkeypatch.setattr(nc.np, "median", spy)
    nc._curl_reading((exact, exact, mask), (slice(None), slice(None)), nc.CURL_RATIO, nc.CURL_FLOOR)
    assert calls == [True, True]
    calls.clear()
    nc._curl_reading((other, exact, mask), (slice(None), slice(None)), nc.CURL_RATIO, nc.CURL_FLOOR)
    assert calls == [True, False]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))


def _bits(a):
    return np.ascontiguousarray(a).view(np.uint64)


def _ref_decode(arr):
    nrm = arr.astype(np.float64)
    return ((2.0 * nrm[:, :, 0] - 255.0) / 255.0,
            (2.0 * nrm[:, :, 1] - 255.0) / 255.0,
            (2.0 * nrm[:, :, 2] - 255.0) / 255.0)


def _all_bytes_rgb(n=512):
    flat = np.arange(n * n, dtype=np.uint32)
    return np.stack([
        (flat % 256).astype(np.uint8),
        ((flat // 256) % 256).astype(np.uint8),
        (flat // 1024).astype(np.uint8),
    ], axis=-1).reshape(n, n, 3)


class _ConvertArray:
    def __init__(self, payload):
        self.payload = payload
        self.convert_calls = 0

    def convert(self, mode):
        self.convert_calls += 1
        assert mode == "RGB"
        return self.payload


class _CountArray:
    def __init__(self, arr):
        self.arr = arr
        self.array_calls = 0

    def __array__(self, *args, **kwargs):
        self.array_calls += 1
        return self.arr


class _SpyNormal:
    def __init__(self, img):
        self.img = img
        self.size = img.size
        self.convert_calls = 0

    def convert(self, mode):
        self.convert_calls += 1
        return self.img.convert(mode)


def _encode_normal(n):
    return np.rint(127.5 * n + 127.5).clip(0, 255).astype(np.uint8)


def _structured_pair(size=512):
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    tx = 2.0 * np.pi * x / 32.0
    ty = 2.0 * np.pi * y / 32.0
    nx = -0.5 * np.cos(tx) * np.sin(ty)
    ny = 0.5 * np.sin(tx) * np.cos(ty)
    nz = np.sqrt(1.0 - nx * nx - ny * ny)
    normal = np.stack([_encode_normal(nx), _encode_normal(ny),
                       _encode_normal(nz)], axis=-1)
    luma = 0.5 + 0.35 * np.sin(tx) * np.sin(ty)
    ab = np.rint(luma * 255.0).clip(0, 255).astype(np.uint8)
    albedo = np.repeat(ab[:, :, None], 3, axis=2)
    return (Image.fromarray(normal, "RGB"),
            Image.fromarray(albedo, "RGB"))


def _raw_report(report):
    return {
        k: (struct.pack(">d", float(v))
            if isinstance(v, (float, np.floating)) else v)
        for k, v in report.items()
    }


def test_normal_lut_exact_immutable_and_all_256_values():
    formula = (2.0 * np.arange(256, dtype=np.float64) - 255.0) / 255.0
    assert isinstance(nc._NORMAL_DECODE_LUT, tuple)
    lut = np.asarray(nc._NORMAL_DECODE_LUT, dtype=np.float64)
    assert lut.dtype == np.float64 and lut.shape == (256,)
    assert np.array_equal(_bits(lut), _bits(formula))
    assert np.array_equal(_bits(lut[::-1]), _bits(-lut))

    rgb = _all_bytes_rgb()
    assert [np.unique(rgb[:, :, i]).size for i in range(3)] == [256] * 3
    got = nc._decode_normal_rgb(Image.fromarray(rgb, "RGB"))
    exp = _ref_decode(rgb)
    for g, e in zip(got, exp):
        assert g.dtype == np.float64 and g.shape == (512, 512)
        assert np.array_equal(_bits(g), _bits(e))


def test_decode_green_inversion_is_bit_exact_negation():
    rgb = _all_bytes_rgb()
    nx, ny, nz = nc._decode_normal_rgb(Image.fromarray(rgb, "RGB"))
    inv = rgb.copy()
    inv[:, :, 1] = (255 - inv[:, :, 1].astype(np.uint16)).astype(np.uint8)
    ix, iy, iz = nc._decode_normal_rgb(Image.fromarray(inv, "RGB"))
    assert np.array_equal(_bits(ix), _bits(nx))
    assert np.array_equal(_bits(iy), _bits(-ny))
    assert np.array_equal(_bits(iz), _bits(nz))


@pytest.mark.parametrize(
    "h,w,expect_lut",
    [
        (511, 512, False),
        (512, 512, True),
        (513, 512, True),
        (1, 262143, False),
        (1, 262144, True),
        (262144, 1, True),
        (2, 131071, False),
        (2, 131072, True),
    ],
)
def test_lut_threshold_below_at_above_and_skinny(monkeypatch, h, w,
                                                   expect_lut):
    assert nc._NORMAL_LUT_MIN_PIXELS == 262144
    sentinel = -123.0
    monkeypatch.setattr(nc, "_NORMAL_DECODE_LUT",
                        tuple([sentinel] * 256))
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    got = nc._decode_normal_rgb(Image.fromarray(arr, "RGB"))
    value = sentinel if expect_lut else -1.0
    for a in got:
        assert a.dtype == np.float64 and a.shape == (h, w)
        assert np.all(a == value)


@pytest.mark.parametrize("mode", ["L", "RGBA", "P"])
def test_non_rgb_modes_convert_once_and_match_reference(mode):
    rgb = _all_bytes_rgb()
    if mode == "L":
        img = Image.fromarray(rgb[:, :, 0], "L")
    elif mode == "RGBA":
        rgba = np.dstack([
            rgb, np.full(rgb.shape[:2], 77, dtype=np.uint8)
        ])
        img = Image.fromarray(rgba, "RGBA")
    else:
        img = Image.fromarray(rgb[:, :, 0], "L").convert("P")
    spy = _SpyNormal(img)
    got = nc._decode_normal_rgb(spy)
    exp = _ref_decode(np.asarray(img.convert("RGB")))
    assert spy.convert_calls == 1
    for g, e in zip(got, exp):
        assert np.array_equal(_bits(g), _bits(e))


def test_small_and_unusual_inputs_keep_reference_decode_and_no_mutation():
    fortran = np.asfortranarray(
        np.arange(512 * 512 * 3, dtype=np.uint32)
        .astype(np.uint8).reshape(512, 512, 3)
    )
    arrays = [
        np.arange(7 * 5 * 3, dtype=np.uint8).reshape(7, 5, 3),
        np.linspace(-255.0, 255.0, 512 * 512 * 3,
                    dtype=np.float32).reshape(512, 512, 3),
        np.arange(512 * 512 * 4, dtype=np.uint8).reshape(512, 512, 4),
        np.arange(17 * 19 * 3, dtype=np.float64)
        .reshape(17, 19, 3).astype(object),
        fortran,
        np.arange(262144 * 3, dtype=np.uint32)
        .reshape(1, 262144, 3).astype(np.uint8),
    ]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for arr in arrays:
            before = arr.copy()
            fake = _ConvertArray(arr)
            got = nc._decode_normal_rgb(fake)
            exp = _ref_decode(arr)
            assert fake.convert_calls == 1
            for g, e in zip(got, exp):
                assert g.dtype == np.float64
                assert np.array_equal(_bits(g), _bits(e))
            assert np.array_equal(arr, before)
    assert not caught


def test_convert_then_asarray_single_call_and_error_order():
    class ConvertBoom:
        def __init__(self):
            self.calls = 0

        def convert(self, mode):
            self.calls += 1
            raise RuntimeError("convert boom")

    cb = ConvertBoom()
    with pytest.raises(RuntimeError, match="convert boom"):
        nc._decode_normal_rgb(cb)
    assert cb.calls == 1

    class ArrayBoom:
        def __array__(self, *args, **kwargs):
            raise ValueError("array boom")

    ab = _ConvertArray(ArrayBoom())
    with pytest.raises(ValueError, match="array boom"):
        nc._decode_normal_rgb(ab)
    assert ab.convert_calls == 1

    payload = _CountArray(np.zeros((3, 4, 3), dtype=np.uint8))
    ca = _ConvertArray(payload)
    nc._decode_normal_rgb(ca)
    assert ca.convert_calls == 1
    assert payload.array_calls == 1


def test_exotic_object_dtype_error_matches_reference():
    arr = np.empty((4, 4, 3), dtype=object)
    arr.fill("x")
    fake = _ConvertArray(arr)
    with pytest.raises(Exception) as ref_err:
        _ref_decode(arr)
    with pytest.raises(Exception) as got_err:
        nc._decode_normal_rgb(fake)
    assert type(got_err.value) is type(ref_err.value)
    assert str(got_err.value) == str(ref_err.value)
    assert fake.convert_calls == 1


def test_detect_mismatch_error_and_no_warning_or_mutation():
    n = Image.new("RGB", (3, 4), (1, 2, 3))
    a = Image.new("RGB", (5, 4), (1, 2, 3))
    spy = _SpyNormal(n)
    with pytest.raises(ValueError) as ei:
        nc.detect(spy, a)
    assert str(ei.value) == (
        "normal map (3, 4) and albedo (5, 4) differ in size"
    )
    assert spy.convert_calls == 0

    normal, albedo = _structured_pair()
    nb = np.asarray(normal).copy()
    ab = np.asarray(albedo).copy()
    spy = _SpyNormal(normal)
    lut_before = nc._NORMAL_DECODE_LUT
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        nc.detect(spy, albedo)
    assert not caught
    assert spy.convert_calls == 1
    assert np.array_equal(np.asarray(normal), nb)
    assert np.array_equal(np.asarray(albedo), ab)
    assert nc._NORMAL_DECODE_LUT is lut_before


def test_structured_both_block_checks_and_green_sign_flip():
    normal, albedo = _structured_pair()
    base = nc.detect(normal, albedo)
    assert base["verdict"] in (nc.OPENGL, nc.DIRECTX)
    assert base["albedo_verdict"] == base["verdict"]
    assert base["curl_verdict"] == base["verdict"]
    assert base["curl_blocks_agree"] is not None
    assert base["curl_blocks_opposed"] is not None
    assert base["albedo_blocks_agree"] is not None
    assert base["albedo_blocks_opposed"] is not None
    assert (base["curl_blocks_agree"]
            + base["curl_blocks_opposed"]) > 0
    assert (base["albedo_blocks_agree"]
            + base["albedo_blocks_opposed"]) > 0
    assert base["blocks_stable"] is True

    arr = np.asarray(normal)
    inv = arr.copy()
    inv[:, :, 1] = (255 - inv[:, :, 1].astype(np.uint16)).astype(
        np.uint8
    )
    flip = nc.detect(Image.fromarray(inv, "RGB"), albedo)
    other = (nc.DIRECTX if base["verdict"] == nc.OPENGL
             else nc.OPENGL)
    assert flip["verdict"] == other
    assert flip["albedo_verdict"] == other
    assert flip["curl_verdict"] == other
    for key in ("curl_blocks_agree", "curl_blocks_opposed",
                "albedo_blocks_agree", "albedo_blocks_opposed"):
        assert flip[key] == base[key]
    assert flip["blocks_stable"] == base["blocks_stable"]


def test_lut_and_fallback_reports_are_bit_and_json_identical(monkeypatch):
    normal, albedo = _structured_pair()
    lut_report = nc.detect(normal, albedo)
    monkeypatch.setattr(nc, "_NORMAL_LUT_MIN_PIXELS", 10 ** 30)
    fallback_report = nc.detect(normal, albedo)
    assert _raw_report(lut_report) == _raw_report(fallback_report)
    assert (json.dumps(nc._json_safe(lut_report), sort_keys=True)
            == json.dumps(nc._json_safe(fallback_report),
                          sort_keys=True))


def test_flat_is_inconclusive_and_report_matches_fallback(monkeypatch):
    normal = Image.new("RGB", (512, 512), (128, 128, 255))
    albedo = Image.new("RGB", (512, 512), (128, 128, 128))
    out = nc.detect(normal, albedo)
    assert out["verdict"] == nc.INCONCLUSIVE
    assert out["albedo_verdict"] == nc.INCONCLUSIVE
    assert out["curl_verdict"] == nc.INCONCLUSIVE
    for key in ("curl_blocks_agree", "curl_blocks_opposed",
                "albedo_blocks_agree", "albedo_blocks_opposed"):
        assert out[key] is None
    assert out["blocks_stable"] is None

    monkeypatch.setattr(nc, "_NORMAL_LUT_MIN_PIXELS", 10 ** 30)
    fallback = nc.detect(normal, albedo)
    assert _raw_report(out) == _raw_report(fallback)
    assert (json.dumps(nc._json_safe(out), sort_keys=True)
            == json.dumps(nc._json_safe(fallback), sort_keys=True))


@pytest.mark.parametrize("readonly", [False, True])
def test_albedo_reading_preserves_mutating_callbacks(monkeypatch, readonly):
    mask = np.array([[True, False], [False, False]])
    alias = mask.view()
    if readonly:
        mask.flags.writeable = False
    data = np.ones(mask.shape)
    calls = []

    def corr(a, b, m):
        calls.append(("corr", int(m.sum())))
        alias[:] = False
        return 0.25

    def verdict(red, green, min_corr):
        calls.append(("verdict", red, math.isnan(green)))
        alias[0, 1] = True
        alias[1, 0] = True
        return nc.INCONCLUSIVE

    monkeypatch.setattr(nc, "_corr", corr)
    monkeypatch.setattr(nc, "_albedo_verdict", verdict)
    result = nc._albedo_reading((data, data, data, mask),
                                (slice(None), slice(None)), 0.02)
    assert calls == [("corr", 1), ("verdict", 0.25, True)]
    assert result["corr_red"] == 0.25
    assert math.isnan(result["corr_green"])
    assert result["pixels"] == 2


def test_albedo_reading_nonboolean_and_subclass_sum(monkeypatch):
    data = np.ones((1, 3))
    window = (slice(None), slice(None))
    monkeypatch.setattr(nc, "_corr", lambda a, b, m: 0.25)
    mask = np.array([[2, 0, 3]])
    assert nc._albedo_reading((data, data, data, mask), window, 0.02)["pixels"] == 5

    calls = []

    class CustomMask(np.ndarray):
        def sum(self, *args, **kwargs):
            calls.append("sum")
            return 17

    custom = mask.astype(bool).view(CustomMask)
    assert nc._albedo_reading((data, data, data, custom), window, 0.02)["pixels"] == 17
    assert calls == ["sum"]


def test_albedo_reading_bool_byte_values_and_strides(monkeypatch):
    mask = np.array([[0, 1, 2, 127, 255]], dtype=np.uint8).view(bool)
    data = np.ones(mask.shape)
    monkeypatch.setattr(nc, "_corr", lambda a, b, m: 0.25)
    for window in [(slice(None), slice(None)), (slice(None), slice(None, None, -2)),
                   (slice(None), slice(0, 0))]:
        expected = int(mask[window].sum())
        assert nc._albedo_reading((data, data, data, mask), window, 0.02)["pixels"] == expected


def test_albedo_reading_verdict_error_precedes_sum(monkeypatch):
    calls = []
    class CustomMask(np.ndarray):
        def sum(self, *args, **kwargs):
            calls.append("sum")
            return 17
    data = np.ones((1, 3))
    mask = np.ones((1, 3), dtype=bool).view(CustomMask)
    monkeypatch.setattr(nc, "_corr", lambda a, b, m: 0.25)
    def verdict(*args):
        calls.append("verdict")
        raise ValueError("verdict")
    monkeypatch.setattr(nc, "_albedo_verdict", verdict)
    with pytest.raises(ValueError, match="verdict"):
        nc._albedo_reading((data, data, data, mask),
                           (slice(None), slice(None)), 0.02)
    assert calls == ["verdict"]


@pytest.mark.parametrize("mode", ["RGB", "L", "RGBA", "P"])
@pytest.mark.parametrize("shape", [(2, 2), (17, 15), (16, 16), (256, 256)])
def test_albedo_luma_channel_arithmetic_exact(mode, shape):
    rows, cols = shape
    values = (np.arange(rows * cols * 3, dtype=np.uint64) % 256).astype(np.uint8)
    rgb = values.reshape(rows, cols, 3)
    im = Image.fromarray(rgb).convert(mode)
    nx = np.linspace(-0.2, 0.2, rows * cols).reshape(rows, cols)
    ny = nx[:, ::-1]
    before = (nx.tobytes(), ny.tobytes(), im.tobytes())
    for blur, detail, luma in [(0, 0.0, 0.0), (6, 0.04, 0.02), (6, 0.04, 1.0)]:
        expected = _ref_albedo_fields(nx, ny, im, blur, detail, luma)
        with np.errstate(all="raise"):
            actual = nc._albedo_fields(nx, ny, im, blur, detail, luma)
        for got, exp in zip(actual, expected):
            _assert_bits_equal(got, exp)
            assert got.strides == exp.strides
    assert (nx.tobytes(), ny.tobytes(), im.tobytes()) == before


def test_albedo_luma_does_not_retry_asarray(monkeypatch):
    original_asarray = np.asarray
    calls = []
    def asarray_once(image):
        calls.append("asarray")
        return None if len(calls) == 1 else original_asarray(image)
    monkeypatch.setattr(np, "asarray", asarray_once)
    xy = np.zeros((3, 3))
    with pytest.raises(AttributeError, match="NoneType.*astype"):
        nc._albedo_fields(xy, xy, Image.new("RGB", (3, 3)), 6, 0.04, 0.02)
    assert calls == ["asarray"]


def test_albedo_luma_fallback_releases_temporary_before_divide(monkeypatch):
    original_asarray = np.asarray
    calls = []
    class Result(np.ndarray):
        def __itruediv__(self, value):
            calls.append("divide")
            return super().__itruediv__(value)
    class Source:
        def astype(self, dtype):
            calls.append("astype")
            return np.full((3, 3, 3), 127, dtype=dtype).view(Result)
        def __del__(self):
            calls.append("release")
        @property
        def dtype(self):
            raise AssertionError("custom source dtype inspected")
    def asarray_first(image):
        calls.append("asarray")
        return Source() if len(calls) == 1 else original_asarray(image)
    monkeypatch.setattr(np, "asarray", asarray_first)
    xy = np.zeros((3, 3))
    nc._albedo_fields(xy, xy, Image.new("RGB", (3, 3)), 6, 0.04, 0.02)
    assert calls == ["asarray", "astype", "release", "divide", "asarray"]


@pytest.mark.parametrize("subclass", [False, True])
def test_albedo_luma_noncontiguous_fallback(monkeypatch, subclass):
    original_asarray = np.asarray
    calls = []
    class CustomRGB(np.ndarray):
        def astype(self, *args, **kwargs):
            calls.append("astype")
            return super().astype(*args, **kwargs).view(np.ndarray)
        @property
        def flags(self):
            raise AssertionError("custom source flags inspected")
    rgb = np.arange(6 * 3 * 3, dtype=np.uint8).reshape(6, 3, 3)[::2]
    im = Image.fromarray(rgb)
    xy = np.linspace(-0.3, 0.3, 9).reshape(3, 3)
    expected = nc._albedo_fields(xy, xy, im, 6, 0.04, 0.02)
    def asarray_first(image):
        calls.append("asarray")
        if len(calls) == 1:
            return rgb.view(CustomRGB) if subclass else rgb
        return original_asarray(image)
    monkeypatch.setattr(np, "asarray", asarray_first)
    actual = nc._albedo_fields(xy, xy, im, 6, 0.04, 0.02)
    for got, exp in zip(actual, expected):
        _assert_bits_equal(got, exp)
    assert calls == (["asarray", "astype", "asarray"] if subclass else ["asarray", "asarray"])


def test_albedo_luma_stock_peak_excludes_full_float_rgb_copy():
    import tracemalloc
    n = 256
    rng = np.random.default_rng(42)
    im = Image.fromarray(rng.integers(10, 246, (n, n, 3), dtype=np.uint8))
    nx, ny = rng.uniform(-0.3, 0.3, (n, n)), rng.uniform(-0.3, 0.3, (n, n))
    nc._albedo_fields(nx, ny, im, 6, 0.04, 0.02)  # warm Pillow and NumPy
    if tracemalloc.is_tracing():
        pytest.skip("requires isolated allocation tracing")
    tracemalloc.start()
    try:
        probe = np.empty((n, n), dtype=np.float64)
        tracked = tracemalloc.get_traced_memory()[0]
        del probe
        if tracked < n * n * 8:
            pytest.skip("NumPy array allocations are not traced")
        tracemalloc.reset_peak()
        nc._albedo_fields(nx, ny, im, 6, 0.04, 0.02)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    # The original HxWx3 float64 copy raised this fixture to ~80 bytes/pixel.
    # Allow generous overhead over the two-channel-at-a-time path (~56 B/pixel).
    assert peak < 72 * n * n
