# -*- coding: utf-8 -*-
"""二维降雨分布模型。"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from config.defaults import SimulationParams


@dataclass
class RainfallResult:
    x: np.ndarray
    z: np.ndarray
    x_grid: np.ndarray
    z_grid: np.ndarray
    rainfall: np.ndarray
    horizontal: np.ndarray
    vertical: np.ndarray
    params: SimulationParams


def horizontal_profile(x: np.ndarray, params: SimulationParams) -> np.ndarray:
    """计算水平分布 H(x)，支持均匀、Gaussian、分段、论文矩形/三角/梯形。"""

    x = np.asarray(x, dtype=float)
    x_left = params.x_left_km
    width = max(params.rain_width_km, 1e-6)
    x_right = x_left + width
    kind = params.horizontal_profile
    out = np.zeros_like(x)

    if kind == "uniform":
        out[(x >= x_left) & (x <= x_right)] = 1.0
        return out

    if kind == "gaussian":
        center = x_left + 0.5 * width
        sigma = max(width / 5.0, 1e-6)
        out = np.exp(-0.5 * ((x - center) / sigma) ** 2)
        out[(x < x_left) | (x > x_right)] = 0.0
        return out

    d = params.shape_d_km
    if kind == "rectangular":
        d = 0.0
    elif kind == "triangular":
        d = width / 2.0
    elif kind == "trapezoidal":
        d = min(max(d, 0.0), width / 2.0)
    elif kind == "piecewise":
        d = min(max(d, 0.0), width / 2.0)
    else:
        d = min(max(d, 0.0), width / 2.0)

    if np.isclose(d, 0.0):
        out[(x >= x_left) & (x <= x_right)] = 1.0
        return out

    left_ramp = (x >= x_left) & (x < x_left + d)
    plateau = (x >= x_left + d) & (x <= x_right - d)
    right_ramp = (x > x_right - d) & (x <= x_right)
    out[left_ramp] = (x[left_ramp] - x_left) / d
    out[plateau] = 1.0
    out[right_ramp] = (x_right - x[right_ramp]) / d
    return np.clip(out, 0.0, 1.0)


def vertical_profile(z: np.ndarray, params: SimulationParams) -> np.ndarray:
    """计算垂直分布 V(z)，返回单位为 mm/h 的等效降水强度。"""

    z = np.asarray(z, dtype=float)
    out = np.zeros_like(z)
    z0 = max(params.freezing_height_km, 1e-6)
    zt = max(params.rain_top_km, z0 + 1e-6)
    kind = params.vertical_profile

    if kind == "uniform":
        out[(z >= 0.0) & (z <= zt)] = params.rain_max
        return out

    if kind == "exponential":
        scale = max(zt / 3.0, 1e-6)
        out = params.rain_max * np.exp(-z / scale)
        out[(z < 0.0) | (z > zt)] = 0.0
        return out

    if kind == "three_layer":
        mixed = max(params.mixed_layer_km, 0.0)
        rain_mask = (z >= 0.0) & (z <= max(z0 - mixed / 2.0, 0.0))
        mixed_mask = (z > max(z0 - mixed / 2.0, 0.0)) & (z <= min(z0 + mixed / 2.0, zt))
        snow_mask = (z > min(z0 + mixed / 2.0, zt)) & (z <= zt)
        out[rain_mask] = params.rain_max
        out[mixed_mask] = 0.7 * params.rain_max
        out[snow_mask] = 0.45 * params.rain_max * ((zt - z[snow_mask]) / max(zt - z0, 1e-6)) ** params.snow_p
        return np.clip(out, 0.0, None)

    # 论文第二章垂直分布：雨层 + 雪层。
    rain_mask = (z >= 0.0) & (z <= z0)
    out[rain_mask] = params.rain_max * (0.85 + 0.15 * ((z0 - z[rain_mask]) / z0) ** 0.62)
    snow_mask = (z > z0) & (z <= zt)
    out[snow_mask] = 0.85 * params.rain_max * ((zt - z[snow_mask]) / (zt - z0)) ** params.snow_p
    return np.clip(out, 0.0, None)


def generate_rainfall_field(params: SimulationParams) -> RainfallResult:
    """生成二维降雨场 R(x,z)=H(x)V(z)。"""

    x = np.linspace(0.0, params.x_max_km, int(params.nx))
    z = np.linspace(0.0, params.rain_top_km, int(params.nz))
    h = horizontal_profile(x, params)
    v = vertical_profile(z, params)
    rainfall = np.outer(v, h)
    x_grid, z_grid = np.meshgrid(x, z)
    return RainfallResult(x=x, z=z, x_grid=x_grid, z_grid=z_grid, rainfall=rainfall, horizontal=h, vertical=v, params=params)
