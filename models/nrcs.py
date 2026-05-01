# -*- coding: utf-8 -*-
"""SAR 降雨测量 NRCS 正演模型。"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from config.defaults import SimulationParams, BAND_PRESETS
from models.rainfall import RainfallResult, horizontal_profile, vertical_profile


@dataclass
class NrcsResult:
    x: np.ndarray
    sigma_srf: np.ndarray
    sigma_vol: np.ndarray
    sigma_sar: np.ndarray
    params: SimulationParams

    @property
    def sigma_srf_db(self) -> np.ndarray:
        return linear_to_db(self.sigma_srf)

    @property
    def sigma_vol_db(self) -> np.ndarray:
        return linear_to_db(self.sigma_vol)

    @property
    def sigma_sar_db(self) -> np.ndarray:
        return linear_to_db(self.sigma_sar)


def db_to_linear(value):
    """dB 转线性单位。"""

    return np.power(10.0, np.asarray(value) / 10.0)


def linear_to_db(value):
    """线性单位转 dB，避免 log(0)。"""

    return 10.0 * np.log10(np.maximum(value, 1e-30))


def k_of_rain(rain_rate: np.ndarray | float, params: SimulationParams):
    """衰减系数 k=aR^b，单位按论文整理稿视为 dB/km。"""

    rain_rate = np.asarray(rain_rate, dtype=float)
    return np.where(rain_rate > 0.0, params.k_a * rain_rate ** params.k_b, 0.0)


def eta_of_rain(rain_rate: np.ndarray | float, params: SimulationParams):
    """体散射系数 eta=C_eta R^j。

    TODO: 这里使用相对量纲占位参数。严格物理模型应由 Ze、介电因子和波长项计算。
    """

    rain_rate = np.asarray(rain_rate, dtype=float)
    wavelength_factor = (3.1 / max(params.wavelength_cm, 1e-6)) ** 4
    return np.where(rain_rate > 0.0, params.eta_c * wavelength_factor * rain_rate ** params.eta_j, 0.0)


def apply_band_preset(params: SimulationParams, band: str) -> SimulationParams:
    """应用波段预设，返回同一个参数对象便于 GUI 更新。"""

    preset = BAND_PRESETS.get(band, BAND_PRESETS["Custom"])
    params.band = band
    params.frequency_ghz = preset["frequency_ghz"]
    params.wavelength_cm = preset["wavelength_cm"]
    params.k_a = preset["k_a"]
    params.k_b = preset["k_b"]
    return params


def _rain_at(x_path, z_path, params: SimulationParams):
    return horizontal_profile(np.asarray(x_path), params) * vertical_profile(np.asarray(z_path), params)


def _surface_path_x(x_ground: float, z: np.ndarray, params: SimulationParams):
    return x_ground - z * np.tan(params.theta_rad)


def _volume_path_x(x_ground: float, z: np.ndarray, params: SimulationParams):
    return x_ground + z / np.tan(params.theta_rad)


def _clamp_height(value: float, params: SimulationParams) -> float:
    return max(0.0, min(float(value), params.rain_top_km))


def surface_bounds(x_ground: float, params: SimulationParams) -> tuple[float, float]:
    """论文 2.4.3 分区：面散射路径积分上下限。"""

    x_left = params.x_left_km
    x_right = params.x_right_km
    tan_theta = np.tan(params.theta_rad)
    if x_ground <= x_left:
        return 0.0, 0.0
    if x_ground <= x_right:
        return 0.0, _clamp_height((x_ground - x_left) / tan_theta, params)
    if x_ground <= x_right + params.rain_top_km * tan_theta:
        return (
            _clamp_height((x_ground - x_right) / tan_theta, params),
            _clamp_height((x_ground - x_left) / tan_theta, params),
        )
    return 0.0, 0.0


def volume_bounds(x_ground: float, params: SimulationParams) -> tuple[float, float]:
    """论文 2.4.3 分区：体散射积分上下限。"""

    x_left = params.x_left_km
    x_right = params.x_right_km
    tan_theta = np.tan(params.theta_rad)
    if x_ground <= x_left:
        return (
            _clamp_height((x_left - x_ground) * tan_theta, params),
            _clamp_height((x_right - x_ground) * tan_theta, params),
        )
    if x_ground <= x_right:
        return 0.0, _clamp_height((x_right - x_ground) * tan_theta, params)
    return 0.0, 0.0


def integrate_k_segment(x_ground: float, z_start: float, z_end: float, params: SimulationParams, path_func, nz: int = 80) -> float:
    """沿指定路径对 k 积分。"""

    if z_end <= z_start:
        return 0.0
    z = np.linspace(z_start, z_end, nz)
    x = path_func(x_ground, z, params)
    rain = _rain_at(x, z, params)
    return float(np.trapz(k_of_rain(rain, params), z))


def integrate_volume_segment(x_ground: float, z_start: float, z_end: float, params: SimulationParams, nz: int = 90) -> float:
    """体散射积分，含散射点到离开雨云路径的双程衰减。"""

    if z_end <= z_start:
        return 0.0
    z = np.linspace(z_start, z_end, nz)
    values = np.zeros_like(z)
    cos_theta = max(np.cos(params.theta_rad), 1e-6)
    for i, zi in enumerate(z):
        xi = _volume_path_x(x_ground, np.array([zi]), params)[0]
        rain_i = _rain_at(np.array([xi]), np.array([zi]), params)[0]
        att_db = 2.0 * integrate_k_segment(x_ground, zi, z_end, params, _volume_path_x, nz=45) / cos_theta
        values[i] = eta_of_rain(rain_i, params) * 10.0 ** (-att_db / 10.0)
    return float(np.trapz(values, z))


def nrcs_at(x_ground: float, params: SimulationParams) -> tuple[float, float, float]:
    """计算单个水平位置的面散射、体散射和总 NRCS。"""

    cos_theta = max(np.cos(params.theta_rad), 1e-6)
    z1_s, z2_s = surface_bounds(x_ground, params)
    att_srf_db = 2.0 * integrate_k_segment(x_ground, z1_s, z2_s, params, _surface_path_x) / cos_theta
    sigma_srf = params.sigma0_linear * 10.0 ** (-att_srf_db / 10.0)
    z1_v, z2_v = volume_bounds(x_ground, params)
    sigma_vol = integrate_volume_segment(x_ground, z1_v, z2_v, params)
    return sigma_srf, sigma_vol, sigma_srf + sigma_vol


def compute_nrcs(params: SimulationParams, rainfall: RainfallResult | None = None) -> NrcsResult:
    """计算整条 SAR 观测剖面的 NRCS 曲线。"""

    x = rainfall.x if rainfall is not None else np.linspace(0.0, params.x_max_km, int(params.nx))
    sigma_srf = np.zeros_like(x)
    sigma_vol = np.zeros_like(x)
    sigma_sar = np.zeros_like(x)
    for i, x_ground in enumerate(x):
        sigma_srf[i], sigma_vol[i], sigma_sar[i] = nrcs_at(float(x_ground), params)
    return NrcsResult(x=x, sigma_srf=sigma_srf, sigma_vol=sigma_vol, sigma_sar=sigma_sar, params=params)
