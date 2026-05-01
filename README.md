# SAR Rainfall Simulation and Retrieval Tool

`SAR Rainfall Simulation and Retrieval Tool` 是一款用于星载 SAR 降雨测量仿真与反演的 Python 桌面科研原型软件。软件基于 PyQt5 构建图形界面，支持二维降雨分布生成、SAR 面散射/体散射/总 NRCS 正演计算，以及基于 MOS 方法的降雨参数反演。

本项目默认参数主要参考刘志坤 2017 年论文《合成孔径雷达用于测雨的算法及天线的研究》中已整理出的典型仿真参数。部分体散射参数、Ku/Ka 波段参数和非 30 deg 入射角下的 MOS 经验系数仍为占位近似值，代码中已用 `TODO` 标注，便于后续替换为更严格的论文或实测参数。

## 运行环境

建议使用 Python 3.10 及以上版本。当前项目依赖：

```text
PyQt5
numpy
matplotlib
pandas
openpyxl
scipy
```

如缺少依赖，可安装：

```powershell
pip install PyQt5 numpy matplotlib pandas openpyxl scipy
```

启动软件：

```powershell
python main.py
```

## 项目结构

```text
.
├── main.py                    # 程序入口
├── config/
│   └── defaults.py            # 默认参数、论文参考参数、波段预设
├── gui/
│   └── main_window.py         # PyQt5 主界面
├── models/
│   ├── rainfall.py            # 二维降雨分布模型
│   ├── nrcs.py                # SAR NRCS 正演模型
│   └── retrieval.py           # MOS 反演模型
├── plotting/
│   └── figures.py             # Matplotlib 绘图函数
└── io_utils/
    └── exporters.py           # PNG、CSV、Excel 导入导出
```

旧文件 `index.html`、`NRCS.py`、`mos_mosvi_inversion.py` 和论文整理 Markdown 保留为参考资料，不作为新 GUI 软件的主入口。

## 界面说明

主界面分为三个区域：

- 左侧：功能选择区，包含 `生成降雨分布`、`计算散射与 NRCS`、`MOS 反演` 三个功能按钮，以及 `运行`、`重置参数`、`保存结果`、`导入 NRCS CSV` 操作按钮。
- 中间：图像和曲线显示区，使用 Matplotlib 嵌入显示二维降雨场、NRCS 曲线、反演对比图和误差指标。
- 右侧：参数设置区和论文参考参数区。用户可修改当前输入参数，并与论文参考值进行对比。

## 主要功能

### 1. 生成降雨分布

软件可生成二维降雨强度场：

```math
R(x,z)=H(x)V(z)
```

支持的水平分布包括：

- 矩形分布
- 三角形分布
- 梯形/分段式分布
- 均匀分布
- 高斯分布

支持的垂直分布包括：

- 论文雨层 + 雪层分布
- 均匀垂直分布
- 指数型垂直衰减分布
- 雨层 + 混合相态层 + 雪层三层结构

输出图像横轴为水平距离 `x`，纵轴为高度 `z`，颜色表示雨强 `R`，单位为 `mm/h`。

### 2. 计算散射与 NRCS

正演模型计算：

```math
\sigma_{SAR}=\sigma_{srf}+\sigma_{vol}
```

其中：

- `sigma_srf`：地表面散射分量
- `sigma_vol`：雨云体散射分量
- `sigma_SAR`：总 NRCS

模型考虑：

- 路径衰减
- 体散射贡献
- 入射角影响
- 频率/波长影响
- X、Ku、Ka 波段预设与自定义频率

NRCS 可在线性单位和 dB 单位之间切换显示。

### 3. MOS 反演

MOS 反演支持两种输入：

- 当前模拟生成的 `sigma_SAR(x)` 曲线
- 外部 CSV 导入的 `x,sigma_sar` 曲线

反演输出包括：

- 最大雨强 `V0_hat`
- 雨区宽度 `w_hat`
- 水平形状参数 `d_hat`
- 雪层/垂直分布参数 `p_hat`
- 反演降雨分布图
- 原始分布与反演分布对比图
- 误差指标 `RMSE`、`MAE`、相关系数 `R`

注意：MOS 中部分经验系数来自论文 `theta=30 deg` 的统计条件。当用户使用其他入射角时，软件仍可运行，但结果应视为近似参考。

## 默认参考参数

| 参数 | 默认值 | 单位 |
|---|---:|---|
| 雨区宽度 `w` | 10 | km |
| 冻结层高度 `z0` | 4.5 | km |
| 雨顶高度 `zt` | 13 | km |
| 入射角 `theta` | 30 | deg |
| 波长 `lambda` | 3.1 | cm |
| 地表 NRCS `sigma0` | -7 | dB |
| 最大雨强 `V0` | 30 | mm/h |
| k-R 参数 `a` | 2.6e-3 | - |
| k-R 参数 `b` | 1.11 | - |
| 体散射参数 `C_eta` | 8e-5 | - |
| 体散射参数 `j_eta` | 1.35 | - |
| 雪层指数 `p` | 0.5 | - |

## CSV 导入格式

MOS 反演支持导入 CSV。必需列：

```text
x,sigma_sar
```

可选列：

```text
sigma_srf,sigma_vol
```

示例：

```csv
x,sigma_sar
0.0,-6.98
0.1,-6.97
0.2,-6.96
```

其中 `x` 单位为 `km`，`sigma_sar` 建议使用 `dB`。

## 结果导出

点击界面中的 `保存结果` 可导出：

- `PNG`：当前图像
- `CSV`：当前结果数据表
- `Excel (.xlsx)`：当前结果数据表

不同功能导出的数据内容不同：

- 降雨分布：`x`、`z`、`rainfall_mm_h`
- NRCS 正演：`x`、面散射/体散射/总散射的线性值和 dB 值
- MOS 反演：反演参数和误差指标

## 核心函数

主要核心接口如下：

```python
generate_rainfall_field(params) -> RainfallResult
compute_nrcs(params, rainfall) -> NrcsResult
mos_retrieve(x, sigma_sar, params, reference_curves=None) -> RetrievalResult
compute_error_metrics(original, retrieved) -> dict
export_result(result, figure, path, file_format)
```

这些函数均与 GUI 解耦，后续可用于脚本批处理、单元测试或更严格的模型替换。

## 已知限制

- Ku/Ka 波段的 k-R 参数目前为工程占位值，需根据论文、ITU 模型或实测资料进一步校准。
- 体散射关系 `eta=C_eta R^j` 为简化相对量模型，严格公式应进一步引入等效雷达反射率因子、介电因子和波长项。
- MOS 经验公式默认适用于论文中的 `theta=30 deg` 场景，其他入射角结果仅供近似参考。
- 当前版本是科研原型，不包含 `.exe` 打包、安装器或自动测试框架。

## 验证记录

开发时已完成以下基本验证：

- 默认参数下 `xL = zt / tan(theta)` 约为 `22.52 km`
- 降雨分布、NRCS 正演、MOS 反演链路可执行
- PyQt5 主窗口可实例化
- 导出用数据表可正常生成

