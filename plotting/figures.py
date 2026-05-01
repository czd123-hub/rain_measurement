# -*- coding: utf-8 -*-
"""Matplotlib 绘图函数。"""

from __future__ import annotations

import numpy as np

from models.rainfall import RainfallResult
from models.nrcs import NrcsResult
from models.retrieval import RetrievalResult, DISTRIBUTION_CN


PLOT_SCALE = 1.2
TITLE_SIZE = int(12 * PLOT_SCALE)
AXIS_LABEL_SIZE = int(11 * PLOT_SCALE)
TICK_SIZE = int(9 * PLOT_SCALE)
LEGEND_SIZE = int(9 * PLOT_SCALE)
COLORBAR_LABEL_SIZE = int(10 * PLOT_SCALE)


def setup_chinese_fonts():
    """设置中文字体。"""

    import matplotlib.pyplot as plt

    plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["font.size"] = AXIS_LABEL_SIZE
    plt.rcParams["axes.titlesize"] = TITLE_SIZE
    plt.rcParams["axes.labelsize"] = AXIS_LABEL_SIZE
    plt.rcParams["xtick.labelsize"] = TICK_SIZE
    plt.rcParams["ytick.labelsize"] = TICK_SIZE
    plt.rcParams["legend.fontsize"] = LEGEND_SIZE


def _style_axis(ax):
    """统一放大 Matplotlib 坐标轴字体。"""

    ax.title.set_fontsize(TITLE_SIZE)
    ax.xaxis.label.set_fontsize(AXIS_LABEL_SIZE)
    ax.yaxis.label.set_fontsize(AXIS_LABEL_SIZE)
    ax.tick_params(axis="both", labelsize=TICK_SIZE)


def _style_colorbar(cbar):
    """统一放大 colorbar 字体。"""

    cbar.ax.yaxis.label.set_fontsize(COLORBAR_LABEL_SIZE)
    cbar.ax.tick_params(labelsize=TICK_SIZE)


def plot_rainfall_field(fig, rainfall: RainfallResult, title: str = "二维降雨强度分布"):
    """绘制二维降雨场。"""

    fig.clear()
    ax = fig.add_subplot(111)
    im = ax.pcolormesh(rainfall.x_grid, rainfall.z_grid, rainfall.rainfall, shading="auto", cmap="Blues")
    ax.set_xlabel("水平距离 x (km)")
    ax.set_ylabel("高度 z (km)")
    ax.set_title(title)
    ax.axvline(rainfall.params.x_left_km, color="r", linestyle="--", linewidth=1.0, label="xL")
    ax.axvline(rainfall.params.x_right_km, color="r", linestyle=":", linewidth=1.0, label="xR")
    ax.legend(loc="upper right", fontsize=LEGEND_SIZE)
    cbar = fig.colorbar(im, ax=ax, label="雨强 R (mm/h)")
    _style_axis(ax)
    _style_colorbar(cbar)
    fig.tight_layout()
    return ax


def plot_nrcs_curves(fig, nrcs: NrcsResult, db: bool = True):
    """绘制面散射、体散射和总 NRCS 曲线。"""

    fig.clear()
    ax = fig.add_subplot(111)
    if db:
        y1, y2, y3 = nrcs.sigma_srf_db, nrcs.sigma_vol_db, nrcs.sigma_sar_db
        ylabel = "NRCS (dB)"
    else:
        y1, y2, y3 = nrcs.sigma_srf, nrcs.sigma_vol, nrcs.sigma_sar
        ylabel = "NRCS (linear)"
    ax.plot(nrcs.x, y1, label="sigma_srf", color="#1463ff", linewidth=1.4)
    ax.plot(nrcs.x, y2, label="sigma_vol", color="#0c9c78", linewidth=1.4)
    ax.plot(nrcs.x, y3, label="sigma_SAR", color="#cf3f35", linewidth=1.7)
    ax.set_xlabel("水平距离 x (km)")
    ax.set_ylabel(ylabel)
    ax.set_title("面散射、体散射和总 NRCS 曲线")
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=LEGEND_SIZE)
    _style_axis(ax)
    fig.tight_layout()
    return ax


def plot_retrieval_result(fig, original: RainfallResult | None, result: RetrievalResult):
    """绘制 MOS 反演图和误差指标。"""

    fig.clear()
    if original is not None:
        axes = fig.subplots(1, 3)
        im0 = axes[0].pcolormesh(original.x_grid, original.z_grid, original.rainfall, shading="auto", cmap="Blues")
        axes[0].set_title("原始降雨分布")
        im1 = axes[1].pcolormesh(result.rainfall.x_grid, result.rainfall.z_grid, result.rainfall.rainfall, shading="auto", cmap="Blues")
        axes[1].set_title("反演降雨分布")
        diff = result.rainfall.rainfall - original.rainfall[: result.rainfall.rainfall.shape[0], : result.rainfall.rainfall.shape[1]]
        im2 = axes[2].pcolormesh(result.rainfall.x_grid, result.rainfall.z_grid, diff, shading="auto", cmap="RdBu_r")
        axes[2].set_title("反演误差")
        for ax in axes:
            ax.set_xlabel("x (km)")
            ax.set_ylabel("z (km)")
            _style_axis(ax)
        for cbar in (
            fig.colorbar(im0, ax=axes[0], label="mm/h"),
            fig.colorbar(im1, ax=axes[1], label="mm/h"),
            fig.colorbar(im2, ax=axes[2], label="mm/h"),
        ):
            _style_colorbar(cbar)
    else:
        ax = fig.add_subplot(111)
        im = ax.pcolormesh(result.rainfall.x_grid, result.rainfall.z_grid, result.rainfall.rainfall, shading="auto", cmap="Blues")
        ax.set_title("反演降雨分布")
        ax.set_xlabel("x (km)")
        ax.set_ylabel("z (km)")
        cbar = fig.colorbar(im, ax=ax, label="mm/h")
        _style_axis(ax)
        _style_colorbar(cbar)

    fig.tight_layout(w_pad=2.0)
