# -*- coding: utf-8 -*-
"""论文参考参数和软件默认参数。"""

from __future__ import annotations

from dataclasses import dataclass, asdict
import math


@dataclass
class SimulationParams:
    """仿真和反演共享参数，单位在字段名或注释中说明。"""

    band: str = "X"
    frequency_ghz: float = 9.65
    wavelength_cm: float = 3.1
    theta_deg: float = 30.0
    rain_max: float = 30.0
    rain_min: float = 0.0
    rain_width_km: float = 10.0
    rain_top_km: float = 13.0
    freezing_height_km: float = 4.5
    mixed_layer_km: float = 0.5
    sigma0_db: float = -7.0
    zr_a: float = 200.0
    zr_b: float = 1.6
    k_a: float = 2.6e-3
    k_b: float = 1.11
    eta_c: float = 8e-5
    eta_j: float = 1.35
    snow_p: float = 0.5
    shape_d_km: float = 3.0
    horizontal_profile: str = "trapezoidal"
    vertical_profile: str = "thesis"
    nx: int = 420
    nz: int = 180
    x_max_km: float = 45.0
    output_db: bool = True

    @property
    def theta_rad(self) -> float:
        return math.radians(self.theta_deg)

    @property
    def x_left_km(self) -> float:
        return self.rain_top_km / math.tan(self.theta_rad)

    @property
    def x_right_km(self) -> float:
        return self.x_left_km + self.rain_width_km

    @property
    def sigma0_linear(self) -> float:
        return 10.0 ** (self.sigma0_db / 10.0)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


PAPER_REFERENCE_PARAMS = SimulationParams()


BAND_PRESETS = {
    # 频率为常见中心频率近似值；X 波段波长对应论文整理稿 3.1 cm。
    "X": {"frequency_ghz": 9.65, "wavelength_cm": 3.1, "k_a": 2.6e-3, "k_b": 1.11},
    # TODO: Ku/Ka 的 k-R 和 eta-R 系数应按论文或 ITU/雷达散射资料进一步校准。
    "Ku": {"frequency_ghz": 13.6, "wavelength_cm": 2.21, "k_a": 5.0e-3, "k_b": 1.12},
    "Ka": {"frequency_ghz": 35.5, "wavelength_cm": 0.845, "k_a": 2.1e-2, "k_b": 1.05},
    "Custom": {"frequency_ghz": 9.65, "wavelength_cm": 3.1, "k_a": 2.6e-3, "k_b": 1.11},
}


PARAMETER_LABELS = {
    "band": ("波段", ""),
    "frequency_ghz": ("频率", "GHz"),
    "wavelength_cm": ("波长", "cm"),
    "theta_deg": ("入射角", "deg"),
    "rain_max": ("最大雨强", "mm/h"),
    "rain_min": ("最小雨强", "mm/h"),
    "rain_width_km": ("雨区宽度", "km"),
    "rain_top_km": ("雨顶高度", "km"),
    "freezing_height_km": ("冻结层高度", "km"),
    "mixed_layer_km": ("混合层厚度", "km"),
    "sigma0_db": ("地表 NRCS", "dB"),
    "zr_a": ("Z-R 参数 A", ""),
    "zr_b": ("Z-R 参数 b", ""),
    "k_a": ("k-R 参数 a", ""),
    "k_b": ("k-R 参数 b", ""),
    "eta_c": ("体散射 C_eta", ""),
    "eta_j": ("体散射 j_eta", ""),
    "snow_p": ("雪层指数 p", ""),
    "shape_d_km": ("水平形状 d", "km"),
    "horizontal_profile": ("水平分布", ""),
    "vertical_profile": ("垂直分布", ""),
    "nx": ("水平采样数", ""),
    "nz": ("垂直采样数", ""),
    "x_max_km": ("显示距离", "km"),
    "output_db": ("输出 dB", ""),
}
