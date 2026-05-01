# -*- coding: utf-8 -*-
"""MOS 降雨参数反演。"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Mapping
import numpy as np

from config.defaults import SimulationParams
from models.rainfall import RainfallResult, generate_rainfall_field
from models.nrcs import db_to_linear, linear_to_db, compute_nrcs


DISTRIBUTION_CN = {
    "rectangular": "矩形",
    "triangular": "三角形",
    "trapezoidal": "梯形",
    "piecewise": "分段式",
    "gaussian": "高斯",
}


@dataclass
class RetrievalResult:
    algorithm: str
    distribution: str
    x_left_hat: float
    x_min_hat: float
    sigma_min_db: float
    w_hat: float
    d_hat: float
    v0_hat: float
    p_hat: float
    score: float
    rainfall: RainfallResult
    metrics: dict[str, float]

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        data.pop("rainfall", None)
        return data


def _arrays(x, sigma_sar) -> tuple[np.ndarray, np.ndarray]:
    xv = np.asarray(x, dtype=float)
    yv = np.asarray(sigma_sar, dtype=float)
    if xv.ndim != 1 or yv.ndim != 1 or xv.size != yv.size:
        raise ValueError("x 与 sigma_sar 必须是一维等长数组")
    if xv.size < 8:
        raise ValueError("MOS 反演至少需要 8 个采样点")
    return xv, yv


def integrate_interval(x: np.ndarray, y: np.ndarray, start: float, end: float) -> float:
    """线性插值后在指定区间做梯形积分。"""

    if end <= start:
        return 0.0
    mask = (x >= start) & (x <= end)
    xs = x[mask]
    ys = y[mask]
    if xs.size < 2:
        return 0.0
    return float(np.trapz(ys, xs))


def detect_rain_start(x: np.ndarray, sigma_db: np.ndarray, params: SimulationParams, window: int = 5) -> float:
    """MOS 六点判别法估计降雨起点。"""

    for i in range(window, sigma_db.size):
        prev = sigma_db[i - window:i]
        mean = float(np.mean(prev))
        rms = float(np.sqrt(np.mean((prev - mean) ** 2)))
        if sigma_db[i] < mean - 3.0 * rms:
            return float(x[i])
    return params.x_left_km


def detect_minimum(x: np.ndarray, sigma_db: np.ndarray) -> tuple[float, float]:
    """寻找 NRCS 最小值位置。"""

    idx = int(np.argmin(sigma_db))
    return float(x[idx]), float(sigma_db[idx])


def mos_features(sigma_db: np.ndarray) -> np.ndarray:
    """统计特征：差分均值、方差、偏度、峰度。"""

    diff = np.diff(sigma_db)
    mean = float(np.mean(diff))
    var = float(np.var(diff, ddof=1)) if diff.size > 1 else 0.0
    std = max(var ** 0.5, 1e-9)
    skew = float(np.mean(((diff - mean) / std) ** 3))
    kurt = float(np.mean(((diff - mean) / std) ** 4))
    return np.array([mean, var, skew, kurt])


def classify_distribution(sigma_db: np.ndarray, reference_curves: Mapping[str, np.ndarray]) -> tuple[str, float]:
    """通过当前曲线与参考曲线统计特征距离判别水平分布。"""

    target = mos_features(sigma_db)
    best_name = "trapezoidal"
    best_score = float("inf")
    for name, curve in reference_curves.items():
        ref = mos_features(np.asarray(curve, dtype=float))
        scale = np.maximum(np.maximum(np.abs(target), np.abs(ref)), 1e-6)
        score = float(np.sqrt(np.sum(((target - ref) / scale) ** 2)))
        if score < best_score:
            best_name = name
            best_score = score
    return best_name, best_score


def rain_width(distribution: str, x_left_hat: float, x_min_hat: float) -> float:
    """论文第三章经验式反演雨区宽度。"""

    dx = max(x_min_hat - x_left_hat, 0.1)
    if distribution == "rectangular":
        return 0.97 * dx
    if distribution == "triangular":
        return 1.61 * dx ** 0.93
    return 0.5 * (0.97 * dx + 1.61 * dx ** 0.93)


def shape_factor(distribution: str, width: float) -> float:
    """由分布类型得到 d。"""

    if distribution == "rectangular":
        return 0.0
    if distribution == "triangular":
        return width / 2.0
    return 0.3 * width


def estimate_v0(x: np.ndarray, sigma_db: np.ndarray, x_left: float, x_min: float, width: float, params: SimulationParams) -> float:
    """论文第三章 V(0) 经验反演式。

    TODO: 该式系数适用于 theta=30 deg，其他入射角需要重新统计回归。
    """

    attenuation_area = integrate_interval(x, params.sigma0_db - sigma_db, x_left, x_min)
    body_area = integrate_interval(x, db_to_linear(sigma_db) - db_to_linear(sigma_db[0]), 0.0, x_left)
    v0 = 1.13 * attenuation_area - 21.62 * body_area - 2.58 * width + 23.3
    return float(np.clip(v0, 0.0, 300.0))


def estimate_p(x: np.ndarray, sigma_db: np.ndarray, x_left: float, width: float, v0_hat: float) -> float:
    """估计雪层指数 p。

    TODO: 平均雪量经验式同样来自论文 theta=30 deg 的统计条件。
    """

    body_area = max(0.0, integrate_interval(x, db_to_linear(sigma_db) - db_to_linear(sigma_db[0]), 0.0, x_left))
    snow_mean = 183.0 * body_area ** 0.94 / max(width, 0.1) ** 1.04
    p_hat = 0.85 * v0_hat / max(snow_mean, 1e-6) - 1.0
    return float(np.clip(p_hat, 0.01, 3.0))


def make_reference_curves(params: SimulationParams) -> dict[str, np.ndarray]:
    """生成 MOS 分布判别用的三类参考 NRCS 曲线。"""

    curves = {}
    for name in ("rectangular", "triangular", "trapezoidal"):
        p = SimulationParams(**params.to_dict())
        p.horizontal_profile = name
        p.shape_d_km = 0.0 if name == "rectangular" else (p.rain_width_km / 2.0 if name == "triangular" else 3.0)
        rain = generate_rainfall_field(p)
        curves[name] = compute_nrcs(p, rain).sigma_sar_db
    return curves


def compute_error_metrics(original: np.ndarray, retrieved: np.ndarray) -> dict[str, float]:
    """计算 RMSE、MAE、相关系数。"""

    a = np.asarray(original, dtype=float).ravel()
    b = np.asarray(retrieved, dtype=float).ravel()
    n = min(a.size, b.size)
    if n == 0:
        return {"RMSE": float("nan"), "MAE": float("nan"), "R": float("nan")}
    a = a[:n]
    b = b[:n]
    diff = a - b
    rmse = float(np.sqrt(np.mean(diff ** 2)))
    mae = float(np.mean(np.abs(diff)))
    corr = float(np.corrcoef(a, b)[0, 1]) if n > 1 and np.std(a) > 0 and np.std(b) > 0 else float("nan")
    return {"RMSE": rmse, "MAE": mae, "R": corr}


def mos_retrieve(x, sigma_sar, params: SimulationParams, reference_curves: Mapping[str, np.ndarray] | None = None, original_rainfall: RainfallResult | None = None) -> RetrievalResult:
    """执行 MOS 反演。输入 sigma_sar 可为 dB；若全为正且较小，仍按 dB 曲线处理。"""

    xv, sigma_db = _arrays(x, sigma_sar)
    if reference_curves is None:
        reference_curves = make_reference_curves(params)
    x_left = detect_rain_start(xv, sigma_db, params)
    x_min, sigma_min = detect_minimum(xv, sigma_db)
    distribution, score = classify_distribution(sigma_db, reference_curves)
    width = rain_width(distribution, x_left, x_min)
    d_hat = shape_factor(distribution, width)
    v0_hat = estimate_v0(xv, sigma_db, x_left, x_min, width, params)
    p_hat = estimate_p(xv, sigma_db, x_left, width, v0_hat)

    retrieved_params = SimulationParams(**params.to_dict())
    retrieved_params.horizontal_profile = distribution
    retrieved_params.rain_width_km = width
    retrieved_params.shape_d_km = d_hat
    retrieved_params.rain_max = v0_hat
    retrieved_params.snow_p = p_hat
    retrieved = generate_rainfall_field(retrieved_params)
    if original_rainfall is None:
        metrics = {"RMSE": float("nan"), "MAE": float("nan"), "R": float("nan")}
    else:
        metrics = compute_error_metrics(original_rainfall.rainfall, retrieved.rainfall)
    return RetrievalResult("MOS", distribution, x_left, x_min, sigma_min, width, d_hat, v0_hat, p_hat, score, retrieved, metrics)
