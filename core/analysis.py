"""Dependency-light numerical engines for GeoSimilarity Compare.

Only NumPy is required. All public functions are deterministic and independent
of QGIS so they can be tested without a running QGIS installation.
"""

from __future__ import annotations

import math
from typing import Dict, Iterable, List, Sequence, Tuple

import numpy as np


class AnalysisError(ValueError):
    """Raised when an analysis input cannot produce a meaningful result."""


def _matrix(values: Sequence[Sequence[float]], name: str = "matrix") -> np.ndarray:
    try:
        array = np.asarray(values, dtype=float)
    except (TypeError, ValueError) as exc:
        raise AnalysisError(f"{name} contains a non-numeric value") from exc
    if array.ndim != 2 or array.shape[0] == 0 or array.shape[1] == 0:
        raise AnalysisError(f"{name} must be a non-empty two-dimensional matrix")
    bad = np.argwhere(~np.isfinite(array))
    if bad.size:
        row, col = bad[0]
        raise AnalysisError(f"{name} contains a missing or infinite value at row {row + 1}, column {col + 1}")
    return array


def _vector(values: Sequence[float], name: str = "values") -> np.ndarray:
    try:
        array = np.asarray(values, dtype=float)
    except (TypeError, ValueError) as exc:
        raise AnalysisError(f"{name} contains a non-numeric value") from exc
    if array.ndim != 1 or array.size == 0:
        raise AnalysisError(f"{name} must be a non-empty one-dimensional vector")
    if not np.all(np.isfinite(array)):
        raise AnalysisError(f"{name} contains a missing or infinite value")
    return array


def validate_k(feature_count: int, k: int) -> int:
    if isinstance(k, bool) or not isinstance(k, (int, np.integer)):
        raise AnalysisError("k must be an integer")
    if k < 1:
        raise AnalysisError("k must be at least 1")
    if feature_count < k + 1:
        raise AnalysisError(f"At least {k + 1} features are required for k={k}")
    return int(k)


def standardize(matrix: Sequence[Sequence[float]], method: str = "zscore") -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Standardize columns and return (transformed, offset, scale).

    zscore uses population standard deviation. minmax scales each column to
    [0, 1]. Constant columns are rejected because they carry no similarity
    information and otherwise conceal an invalid modelling choice.
    """
    array = _matrix(matrix, "environmental matrix")
    if method == "zscore":
        offset = array.mean(axis=0)
        scale = array.std(axis=0)
    elif method == "minmax":
        offset = array.min(axis=0)
        scale = array.max(axis=0) - offset
    else:
        raise AnalysisError("Unknown standardization method; use zscore or minmax")
    constant = np.flatnonzero(scale <= np.finfo(float).eps)
    if constant.size:
        raise AnalysisError(f"Environmental field {int(constant[0]) + 1} is constant and cannot be used")
    return (array - offset) / scale, offset, scale


def similarity_to_reference(
    reference: Sequence[Sequence[float]],
    candidates: Sequence[Sequence[float]],
    method: str = "zscore",
) -> Dict[str, np.ndarray]:
    """Compare candidate rows with the mean environmental reference profile.

    Distance is root-mean-square standardized attribute difference. Similarity
    is 100 * exp(-distance), so identical profiles score 100 and scores approach
    zero as dissimilarity grows. Reference and candidates are scaled together.
    """
    ref = _matrix(reference, "reference matrix")
    cand = _matrix(candidates, "candidate matrix")
    if ref.shape[1] != cand.shape[1]:
        raise AnalysisError("Reference and candidate field counts differ")
    combined = np.vstack([ref, cand])
    scaled, offset, scale = standardize(combined, method)
    ref_scaled = scaled[: ref.shape[0]]
    cand_scaled = scaled[ref.shape[0] :]
    profile = ref_scaled.mean(axis=0)
    distances = np.sqrt(np.mean((cand_scaled - profile) ** 2, axis=1))
    scores = 100.0 * np.exp(-distances)
    order = np.lexsort((np.arange(scores.size), -scores))
    ranks = np.empty(scores.size, dtype=int)
    ranks[order] = np.arange(1, scores.size + 1)
    return {
        "distance": distances,
        "score": scores,
        "rank": ranks,
        "profile": profile,
        "offset": offset,
        "scale": scale,
    }


def _nearest_indices(distances: np.ndarray, self_index: int, k: int) -> np.ndarray:
    distances = distances.copy()
    distances[self_index] = np.inf
    return np.lexsort((np.arange(distances.size), distances))[:k]


def _weighted_mean(values: np.ndarray, distances: np.ndarray, mode: str) -> float:
    selected = values if mode == "uniform" else None
    if mode == "uniform":
        return float(np.mean(selected))
    if mode == "spatial":
        zero = distances <= np.finfo(float).eps
        if np.any(zero):
            return float(np.mean(values[zero]))
        weights = 1.0 / distances
    elif mode == "similarity":
        weights = np.exp(-distances)
    else:
        raise AnalysisError("Unknown prediction weighting mode")
    weight_sum = float(weights.sum())
    if weight_sum <= 0 or not math.isfinite(weight_sum):
        return float(np.mean(values))
    return float(np.dot(weights, values) / weight_sum)


def local_heterogeneity(
    values: Sequence[float],
    coordinates: Sequence[Sequence[float]],
    k: int = 5,
) -> Dict[str, np.ndarray]:
    """Calculate focal-plus-k-neighbour statistics using spatial neighbours.

    hetero_idx is local standard deviation divided by global standard
    deviation. Classes are Low (<0.5), Moderate (0.5–1.0), High (>=1.0).
    """
    target = _vector(values, "target field")
    coords = _matrix(coordinates, "coordinates")
    if target.size != coords.shape[0] or coords.shape[1] != 2:
        raise AnalysisError("Target values and coordinate rows must have matching lengths")
    k = validate_k(target.size, k)
    global_std = float(target.std())
    if global_std <= np.finfo(float).eps:
        raise AnalysisError("The target field is constant; heterogeneity is undefined")
    count = target.size
    local_mean = np.zeros(count)
    local_std = np.zeros(count)
    local_cv = np.full(count, np.nan)
    hetero_idx = np.zeros(count)
    classes: List[str] = []
    for i in range(count):
        distances = np.hypot(coords[:, 0] - coords[i, 0], coords[:, 1] - coords[i, 1])
        neighbours = _nearest_indices(distances, i, k)
        local_values = target[np.concatenate([[i], neighbours])]
        mean = float(local_values.mean())
        std = float(local_values.std())
        index = std / global_std
        local_mean[i] = mean
        local_std[i] = std
        hetero_idx[i] = index
        if abs(mean) > np.finfo(float).eps:
            local_cv[i] = std / abs(mean)
        classes.append("High" if index >= 1.0 else "Moderate" if index >= 0.5 else "Low")
    return {
        "local_mean": local_mean,
        "local_std": local_std,
        "local_cv": local_cv,
        "hetero_idx": hetero_idx,
        "hetero_cls": np.asarray(classes, dtype=object),
    }


def compare_predictions(
    values: Sequence[float],
    coordinates: Sequence[Sequence[float]],
    environment: Sequence[Sequence[float]],
    k: int = 5,
    standardization: str = "zscore",
    heterogeneity_k: int | None = None,
) -> Dict[str, object]:
    """Leave-one-out comparison of spatial and environmental neighbour models.

    Every feature is predicted from k *other* features. Spatial neighbours use
    inverse-distance weights. Environmental neighbours use exp(-RMS distance)
    weights. The same k is used for a fair comparison.
    """
    target = _vector(values, "target field")
    coords = _matrix(coordinates, "coordinates")
    env = _matrix(environment, "environmental matrix")
    count = target.size
    if coords.shape != (count, 2) or env.shape[0] != count:
        raise AnalysisError("Target, coordinate and environmental row counts differ")
    k = validate_k(count, k)
    scaled, _, _ = standardize(env, standardization)
    near_pred = np.zeros(count)
    sim_pred = np.zeros(count)
    for i in range(count):
        spatial_distances = np.hypot(coords[:, 0] - coords[i, 0], coords[:, 1] - coords[i, 1])
        env_distances = np.sqrt(np.mean((scaled - scaled[i]) ** 2, axis=1))
        near_idx = _nearest_indices(spatial_distances, i, k)
        sim_idx = _nearest_indices(env_distances, i, k)
        near_pred[i] = _weighted_mean(target[near_idx], spatial_distances[near_idx], "spatial")
        sim_pred[i] = _weighted_mean(target[sim_idx], env_distances[sim_idx], "similarity")
    near_error = near_pred - target
    sim_error = sim_pred - target
    abs_near = np.abs(near_error)
    abs_sim = np.abs(sim_error)
    better = np.where(
        np.isclose(abs_near, abs_sim, rtol=0.0, atol=1e-12),
        "Tie",
        np.where(abs_near < abs_sim, "Spatial proximity", "Environmental similarity"),
    )
    h_k = k if heterogeneity_k is None else validate_k(count, heterogeneity_k)
    heterogeneity = local_heterogeneity(target, coords, h_k)

    def mae(errors: np.ndarray) -> float:
        return float(np.mean(np.abs(errors)))

    def rmse(errors: np.ndarray) -> float:
        return float(np.sqrt(np.mean(errors**2)))

    near_rmse = rmse(near_error)
    sim_rmse = rmse(sim_error)
    winner = "Tie" if math.isclose(near_rmse, sim_rmse, abs_tol=1e-12) else "Spatial proximity" if near_rmse < sim_rmse else "Environmental similarity"
    summary = {
        "feature_count": count,
        "k": k,
        "heterogeneity_k": h_k,
        "standardization": standardization,
        "near_mae": mae(near_error),
        "sim_mae": mae(sim_error),
        "near_rmse": near_rmse,
        "sim_rmse": sim_rmse,
        "winner": winner,
        "near_wins": int(np.sum(better == "Spatial proximity")),
        "sim_wins": int(np.sum(better == "Environmental similarity")),
        "ties": int(np.sum(better == "Tie")),
        "mean_hetero_idx": float(np.mean(heterogeneity["hetero_idx"])),
    }
    return {
        "near_pred": near_pred,
        "sim_pred": sim_pred,
        "near_error": near_error,
        "sim_error": sim_error,
        "abs_near_error": abs_near,
        "abs_sim_error": abs_sim,
        "better": better,
        "summary": summary,
        **heterogeneity,
    }
