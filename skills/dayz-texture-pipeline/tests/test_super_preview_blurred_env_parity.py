import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL.Image")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import super_preview as sp

sp._load_dependencies()


def _reference_blurred_env(levels, normal, roughness, samples=64):
    """Pre-change implementation, kept for exact parity checks."""
    order = (np.arange(samples) + 0.5) / samples
    turn = np.arange(samples) * np.pi * (3.0 - np.sqrt(5.0))
    camera = np.array(sp._TOWARDS_CAMERA)
    facing = np.clip(normal @ camera, 1e-3, 1.0)[..., None]
    axis = 2.0 * facing * normal - camera
    up = np.where(np.abs(axis[:, 1:2]) < 0.9, [[0.0, 1.0, 0.0]], [[1.0, 0.0, 0.0]])
    side = np.cross(up, axis)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    other = np.cross(axis, side)
    alpha = np.maximum(roughness, 0.03) ** 2
    texel = 2.0 / levels[0].shape[0]
    level = np.log2(np.maximum(alpha * 2.0 / np.sqrt(samples), 1e-6) / texel)
    total, weights = np.zeros(axis.shape), np.zeros((len(axis), 1))
    for part, angle in zip(order, turn):
        cosine = np.sqrt((1 - part) / (1 + (alpha ** 2 - 1) * part))
        sine = np.sqrt(np.clip(1 - cosine ** 2, 0, 1))
        half = (axis * cosine[:, None] + side * (sine * np.cos(angle))[:, None]
                + other * (sine * np.sin(angle))[:, None])
        lit = 2.0 * cosine[:, None] * half - axis
        weight = np.clip((lit * axis).sum(axis=1), 0.0, None)[:, None]
        total += sp._env(levels, lit, level) * weight
        weights += weight
    return total / np.maximum(weights, 1e-6)


def _material_levels(dtype=np.float64):
    """Four ordinary synthetic generic-material LODs, 2:1 maps."""
    sizes = ((64, 32), (32, 16), (16, 8), (8, 4))
    levels = []
    for lod, (height, width) in enumerate(sizes):
        yy, xx = np.mgrid[0:height, 0:width]
        x = (xx + 0.5) / width
        y = (yy + 0.5) / height
        rgb = np.stack((
            0.10 + 0.35 * x + 0.07 * lod,
            0.12 + 0.30 * y + 0.05 * lod,
            0.14 + 0.22 * (0.5 + 0.5 * np.sin(2 * np.pi * (x + y))) + 0.04 * lod,
        ), axis=-1)
        levels.append(np.asarray(rgb, dtype=dtype))
    return levels


def _sphere_normals(count=37):
    i = np.arange(count, dtype=np.float64) + 0.5
    z = 1.0 - 2.0 * i / count
    radius = np.sqrt(np.maximum(0.0, 1.0 - z * z))
    phi = np.pi * (1.0 + np.sqrt(5.0)) * i
    return np.stack((radius * np.cos(phi), radius * np.sin(phi), z), axis=1)


def _varying_roughness(count=37):
    roughness = 0.02 + 0.97 * ((np.arange(count) * 0.618033988749895) % 1.0)
    roughness[:4] = (0.01, 0.03, 0.25, 0.99)
    return roughness


@pytest.mark.parametrize("samples", [1, 8, 64])
def test_blurred_env_exact_parity(samples):
    levels = _material_levels()
    normal = _sphere_normals()
    roughness = _varying_roughness()
    levels_before = [level.copy() for level in levels]
    normal_before = normal.copy()
    roughness_before = roughness.copy()

    expected = _reference_blurred_env(levels, normal, roughness, samples)
    actual = sp.blurred_env(levels, normal, roughness, samples)

    assert actual.shape == expected.shape
    assert actual.dtype == expected.dtype
    assert np.array_equal(actual, expected), (
        f"max_abs_diff={np.max(np.abs(actual - expected))!r} "
        f"mean_abs_diff={np.mean(np.abs(actual - expected))!r}")
    assert all(np.array_equal(a, b) for a, b in zip(levels, levels_before))
    assert np.array_equal(normal, normal_before)
    assert np.array_equal(roughness, roughness_before)


@pytest.mark.parametrize("dtype", [np.float64, np.float32])
def test_blurred_env_broadcast_and_dtype_parity(dtype):
    levels = _material_levels(dtype)
    normal = _sphere_normals(17).astype(dtype)
    roughness = np.array([0.22], dtype=dtype)

    expected = _reference_blurred_env(levels, normal, roughness, 8)
    actual = sp.blurred_env(levels, normal, roughness, 8)

    assert actual.shape == expected.shape
    assert actual.dtype == expected.dtype
    assert np.array_equal(actual, expected)


def test_blurred_env_nan_texture_parity():
    levels = _material_levels()
    levels[1][3, 5, 0] = np.nan
    normal = _sphere_normals(17)
    roughness = _varying_roughness(17)

    expected = _reference_blurred_env(levels, normal, roughness, 8)
    actual = sp.blurred_env(levels, normal, roughness, 8)

    assert actual.shape == expected.shape
    assert actual.dtype == expected.dtype
    assert np.array_equal(actual, expected, equal_nan=True)

@pytest.mark.parametrize("samples", [0, -1])
def test_empty_sample_loop_parity(samples):
    levels = _material_levels()
    normal = _sphere_normals()
    roughness = _varying_roughness()
    with np.errstate(divide="ignore", invalid="ignore"):
        expected = _reference_blurred_env(levels, normal, roughness, samples)
        actual = sp.blurred_env(levels, normal, roughness, samples)
    assert np.array_equal(actual, expected)
