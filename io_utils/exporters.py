# -*- coding: utf-8 -*-
"""结果导入导出工具。"""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import numpy as np

from models.rainfall import RainfallResult
from models.nrcs import NrcsResult
from models.retrieval import RetrievalResult


def rainfall_to_dataframe(result: RainfallResult) -> pd.DataFrame:
    """将二维降雨场转成长表。"""

    return pd.DataFrame({
        "x": result.x_grid.ravel(),
        "z": result.z_grid.ravel(),
        "rainfall_mm_h": result.rainfall.ravel(),
    })


def nrcs_to_dataframe(result: NrcsResult) -> pd.DataFrame:
    """将 NRCS 曲线转表。"""

    return pd.DataFrame({
        "x": result.x,
        "sigma_srf_linear": result.sigma_srf,
        "sigma_vol_linear": result.sigma_vol,
        "sigma_sar_linear": result.sigma_sar,
        "sigma_srf_db": result.sigma_srf_db,
        "sigma_vol_db": result.sigma_vol_db,
        "sigma_sar_db": result.sigma_sar_db,
    })


def retrieval_to_dataframe(result: RetrievalResult) -> pd.DataFrame:
    """将反演参数和指标转表。"""

    rows = result.to_dict()
    metrics = rows.pop("metrics", {})
    rows.update({f"metric_{k}": v for k, v in metrics.items()})
    return pd.DataFrame([rows])


def load_nrcs_csv(path: str | Path) -> pd.DataFrame:
    """读取外部 NRCS CSV，要求 x 和 sigma_sar 两列。"""

    df = pd.read_csv(path)
    lower = {col.lower(): col for col in df.columns}
    if "x" not in lower or "sigma_sar" not in lower:
        raise ValueError("CSV 必须包含 x 和 sigma_sar 两列")
    out = pd.DataFrame({"x": df[lower["x"]].astype(float), "sigma_sar": df[lower["sigma_sar"]].astype(float)})
    for optional in ("sigma_srf", "sigma_vol"):
        if optional in lower:
            out[optional] = df[lower[optional]].astype(float)
    return out


def export_result(result, figure, path: str | Path, file_format: str):
    """统一导出入口，支持 PNG、CSV、Excel。"""

    path = Path(path)
    fmt = file_format.lower()
    if fmt == "png":
        figure.savefig(path, dpi=180, bbox_inches="tight")
        return
    if isinstance(result, RainfallResult):
        df = rainfall_to_dataframe(result)
    elif isinstance(result, NrcsResult):
        df = nrcs_to_dataframe(result)
    elif isinstance(result, RetrievalResult):
        df = retrieval_to_dataframe(result)
    elif isinstance(result, pd.DataFrame):
        df = result
    else:
        df = pd.DataFrame(np.asarray(result))

    if fmt == "csv":
        df.to_csv(path, index=False, encoding="utf-8-sig")
    elif fmt in {"xlsx", "excel"}:
        df.to_excel(path, index=False)
    else:
        raise ValueError(f"不支持的导出格式: {file_format}")
