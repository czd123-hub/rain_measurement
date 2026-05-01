# -*- coding: utf-8 -*-
"""SAR Rainfall Simulation and Retrieval Tool 主界面。"""

from __future__ import annotations

from pathlib import Path
import traceback

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QAction,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from config.defaults import BAND_PRESETS, PARAMETER_LABELS, PAPER_REFERENCE_PARAMS, SimulationParams
from io_utils.exporters import export_result, load_nrcs_csv
from models.rainfall import RainfallResult, generate_rainfall_field
from models.nrcs import NrcsResult, apply_band_preset, compute_nrcs
from models.retrieval import RetrievalResult, make_reference_curves, mos_retrieve
from plotting.figures import plot_nrcs_curves, plot_rainfall_field, plot_retrieval_result, setup_chinese_fonts


UI_SCALE = 1.25


def scaled(value: int | float) -> int:
    """按统一界面缩放系数换算像素尺寸。"""

    return int(round(value * UI_SCALE))


def scaled_pt(value: int | float) -> int:
    """按统一界面缩放系数换算字体字号。"""

    return int(round(value * UI_SCALE))


class MainWindow(QMainWindow):
    """三栏式科研 GUI。"""

    def __init__(self):
        super().__init__()
        setup_chinese_fonts()
        self.setFont(QFont("Microsoft YaHei", scaled_pt(11)))
        self.setWindowTitle("SAR Rainfall Simulation and Retrieval Tool")
        self.resize(scaled(1420), scaled(860))
        self.setMinimumSize(scaled(1180), scaled(720))

        self.params = SimulationParams()
        self.current_mode = "rainfall"
        self.current_rainfall: RainfallResult | None = None
        self.current_nrcs: NrcsResult | None = None
        self.current_retrieval: RetrievalResult | None = None
        self.imported_nrcs = None
        self.current_result = None

        self.inputs: dict[str, QWidget] = {}
        self._build_menu()
        self._build_ui()
        self._load_params_to_widgets()
        self.run_current()

    def _build_menu(self):
        file_menu = self.menuBar().addMenu("文件")
        import_action = QAction("导入 NRCS CSV", self)
        import_action.triggered.connect(self.import_nrcs_csv)
        file_menu.addAction(import_action)

        save_action = QAction("保存结果", self)
        save_action.triggered.connect(self.save_result)
        file_menu.addAction(save_action)

        help_menu = self.menuBar().addMenu("帮助")
        about_action = QAction("关于", self)
        about_action.triggered.connect(
            lambda: QMessageBox.information(
                self,
                "关于",
                "SAR Rainfall Simulation and Retrieval Tool\n星载 SAR 降雨测量仿真与反演科研原型软件。",
            )
        )
        help_menu.addAction(about_action)

    def _build_ui(self):
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        title = QLabel("SAR Rainfall Simulation and Retrieval Tool")
        title.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        title.setObjectName("title")
        title.setFixedHeight(scaled(62))
        title.setContentsMargins(scaled(20), 0, scaled(20), 0)
        root.addWidget(title)

        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter, stretch=1)

        splitter.addWidget(self._build_left_panel())
        splitter.addWidget(self._build_center_panel())
        splitter.addWidget(self._build_right_panel())
        splitter.setSizes([scaled(240), scaled(980), scaled(400)])

        self.setCentralWidget(central)
        self.setStyleSheet(
            f"""
            QMainWindow, QWidget {{
                background: #F5F7FA;
                color: #1f2933;
                font-family: "Microsoft YaHei", Arial, sans-serif;
                font-size: {scaled_pt(11)}pt;
            }}
            QLabel#title {{
                font-size: {scaled_pt(13)}pt;
                font-weight: 700;
                background: #ffffff;
                border-bottom: 1px solid #d9dee7;
            }}
            QPushButton {{
                min-height: {scaled(36)}px;
                padding: {scaled(6)}px {scaled(12)}px;
                border: 1px solid #b9c2cf;
                background: #ffffff;
                border-radius: {scaled(4)}px;
                font-size: {scaled_pt(11)}pt;
            }}
            QPushButton:hover {{ background: #eef4ff; }}
            QPushButton[active="true"] {{ background: #2563EB; color: white; border-color: #2563EB; }}
            QPushButton[primary="true"] {{ background: #2563EB; color: white; border-color: #2563EB; font-weight: 600; }}
            QFrame#navPanel {{
                background: #F5F7FA;
                border-right: 1px solid #D0D7DE;
            }}
            QFrame#contentCard {{
                background: #ffffff;
                border: 1px solid #D0D7DE;
                border-radius: {scaled(6)}px;
            }}
            QLabel#sectionTitle {{
                background: #ffffff;
                font-size: {scaled_pt(12)}pt;
                font-weight: 700;
                padding: {scaled(8)}px {scaled(12)}px;
                border-bottom: 1px solid #E5E7EB;
            }}
            QComboBox, QDoubleSpinBox, QSpinBox, QLineEdit {{
                min-height: {scaled(30)}px;
                font-size: {scaled_pt(11)}pt;
                padding-left: {scaled(6)}px;
            }}
            QCheckBox {{
                min-height: {scaled(30)}px;
                font-size: {scaled_pt(11)}pt;
            }}
            QGroupBox {{
                font-weight: 600;
                border: 1px solid #D0D7DE;
                border-radius: {scaled(6)}px;
                margin-top: {scaled(10)}px;
                padding-top: {scaled(14)}px;
                background: #ffffff;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: {scaled(10)}px;
                padding: 0 {scaled(5)}px;
            }}
            QTableWidget {{
                background: #ffffff;
                gridline-color: #e0e4eb;
                font-size: {scaled_pt(10)}pt;
            }}
            QHeaderView::section {{
                min-height: {scaled(30)}px;
                font-size: {scaled_pt(10)}pt;
                font-weight: 600;
                background: #ffffff;
            }}
            QTabWidget::pane {{
                border: 1px solid #D0D7DE;
                background: #ffffff;
                border-radius: {scaled(6)}px;
            }}
            QTabBar::tab {{
                background: #EEF2F7;
                padding: {scaled(8)}px {scaled(14)}px;
                border: 1px solid #D0D7DE;
                border-bottom: none;
            }}
            QTabBar::tab:selected {{
                background: #ffffff;
                color: #2563EB;
                font-weight: 600;
            }}
            QGroupBox QLabel {{
                min-width: {scaled(112)}px;
            }}
            """
        )

    def _build_left_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("navPanel")
        panel.setFixedWidth(scaled(240))
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(scaled(12), scaled(16), scaled(12), scaled(12))
        layout.setSpacing(scaled(8))

        self.mode_buttons = {}
        for text, mode in [
            ("降雨分布", "rainfall"),
            ("散射 / NRCS", "nrcs"),
            ("MOS 反演", "retrieval"),
        ]:
            btn = QPushButton(text)
            btn.setMinimumHeight(scaled(46))
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, m=mode: self.set_mode(m))
            self.mode_buttons[mode] = btn
            layout.addWidget(btn)

        layout.addStretch(1)
        self._update_mode_buttons()
        return panel

    def _build_center_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(scaled(12), scaled(12), scaled(12), scaled(12))
        layout.setSpacing(scaled(10))

        toolbar = QFrame()
        toolbar.setObjectName("contentCard")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(scaled(12), scaled(8), scaled(12), scaled(8))
        toolbar_layout.setSpacing(scaled(8))
        run_btn = QPushButton("运行")
        run_btn.setProperty("primary", "true")
        run_btn.clicked.connect(self.run_current)
        reset_btn = QPushButton("重置")
        reset_btn.clicked.connect(self.reset_params)
        save_image_btn = QPushButton("保存图片")
        save_image_btn.clicked.connect(self.save_image_result)
        export_csv_btn = QPushButton("导出 CSV")
        export_csv_btn.clicked.connect(self.export_csv_result)
        import_btn = QPushButton("导入 NRCS")
        import_btn.clicked.connect(self.import_nrcs_csv)
        for btn in (run_btn, reset_btn, save_image_btn, export_csv_btn, import_btn):
            btn.setMinimumHeight(scaled(38))
            toolbar_layout.addWidget(btn)
        toolbar_layout.addStretch(1)
        layout.addWidget(toolbar)

        work_splitter = QSplitter(Qt.Vertical)
        layout.addWidget(work_splitter, stretch=1)

        figure_card = QFrame()
        figure_card.setObjectName("contentCard")
        figure_layout = QVBoxLayout(figure_card)
        figure_layout.setContentsMargins(0, 0, 0, 0)
        figure_layout.setSpacing(0)
        figure_title = QLabel("结果可视化")
        figure_title.setObjectName("sectionTitle")
        figure_layout.addWidget(figure_title)
        self.figure = Figure(figsize=(8, 5), dpi=110, constrained_layout=False)
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        figure_layout.addWidget(self.canvas, stretch=1)
        work_splitter.addWidget(figure_card)

        table_card = QFrame()
        table_card.setObjectName("contentCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(0)
        table_title = QLabel("计算结果 / 反演指标")
        table_title.setObjectName("sectionTitle")
        table_layout.addWidget(table_title)
        self.result_table = QTableWidget(0, 2)
        self.result_table.setHorizontalHeaderLabels(["指标", "值"])
        self.result_table.horizontalHeader().setStretchLastSection(True)
        self.result_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.result_table.verticalHeader().setDefaultSectionSize(scaled(30))
        self.result_table.setMinimumHeight(scaled(170))
        table_layout.addWidget(self.result_table, stretch=1)
        work_splitter.addWidget(table_card)
        work_splitter.setSizes([scaled(620), scaled(260)])
        return panel

    def _build_right_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(scaled(360))
        panel.setMaximumWidth(scaled(430))
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(scaled(12), scaled(12), scaled(12), scaled(12))
        layout.setSpacing(scaled(8))

        tabs = QTabWidget()
        tabs.addTab(self._scroll_page(self._build_input_group()), "当前参数")
        tabs.addTab(self._scroll_page(self._build_reference_group()), "论文参考参数")
        layout.addWidget(tabs)
        return panel

    def _scroll_page(self, widget: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(widget)
        return scroll

    def _build_input_group(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(scaled(8), scaled(8), scaled(8), scaled(8))
        layout.setSpacing(scaled(12))

        self.inputs["band"] = self._combo(["X", "Ku", "Ka", "Custom"])
        self.inputs["band"].currentTextChanged.connect(self.on_band_changed)
        self.inputs["horizontal_profile"] = self._combo([
            ("梯形/论文默认", "trapezoidal"),
            ("矩形", "rectangular"),
            ("三角形", "triangular"),
            ("均匀", "uniform"),
            ("高斯", "gaussian"),
            ("分段式", "piecewise"),
        ])
        self.inputs["vertical_profile"] = self._combo([
            ("论文雨层+雪层", "thesis"),
            ("均匀垂直", "uniform"),
            ("指数衰减", "exponential"),
            ("雨层+混合层+雪层", "three_layer"),
        ])

        numeric_specs = {
            "frequency_ghz": (0.1, 100.0, 3, 0.1),
            "wavelength_cm": (0.1, 100.0, 3, 0.1),
            "theta_deg": (1.0, 80.0, 2, 0.5),
            "rain_max": (0.0, 300.0, 2, 1.0),
            "rain_min": (0.0, 300.0, 2, 1.0),
            "rain_width_km": (0.1, 100.0, 2, 0.5),
            "rain_top_km": (0.1, 30.0, 2, 0.5),
            "freezing_height_km": (0.1, 20.0, 2, 0.5),
            "mixed_layer_km": (0.0, 5.0, 2, 0.1),
            "sigma0_db": (-60.0, 30.0, 2, 0.5),
            "zr_a": (0.0, 1000.0, 2, 1.0),
            "zr_b": (0.1, 5.0, 3, 0.05),
            "k_a": (0.0, 1.0, 6, 0.0005),
            "k_b": (0.1, 5.0, 3, 0.05),
            "eta_c": (0.0, 1.0, 7, 0.00001),
            "eta_j": (0.1, 5.0, 3, 0.05),
            "snow_p": (0.01, 5.0, 3, 0.05),
            "shape_d_km": (0.0, 50.0, 2, 0.5),
            "x_max_km": (5.0, 200.0, 1, 5.0),
        }
        for key, spec in numeric_specs.items():
            self.inputs[key] = self._double_spin(*spec)
        self.inputs["nx"] = self._int_spin(80, 1600, 20)
        self.inputs["nz"] = self._int_spin(40, 800, 20)
        self.inputs["output_db"] = QCheckBox("以 dB 显示 NRCS")
        self.inputs["output_db"].setMinimumHeight(scaled(30))

        layout.addWidget(self._param_group("雷达参数", ["band", "frequency_ghz", "wavelength_cm", "theta_deg"]))
        layout.addWidget(self._param_group("降雨几何参数", ["horizontal_profile", "vertical_profile", "rain_width_km", "rain_top_km", "freezing_height_km", "mixed_layer_km", "shape_d_km"]))
        layout.addWidget(self._param_group("降雨强度参数", ["rain_max", "rain_min"]))
        layout.addWidget(self._param_group("散射经验参数", ["sigma0_db", "zr_a", "zr_b", "k_a", "k_b", "eta_c", "eta_j", "snow_p"]))
        layout.addWidget(self._param_group("显示参数", ["x_max_km", "nx", "nz", "output_db"]))
        layout.addStretch(1)
        return page

    def _combo(self, items) -> QComboBox:
        combo = QComboBox()
        combo.setMinimumHeight(scaled(30))
        combo.setMinimumWidth(scaled(190))
        for item in items:
            if isinstance(item, tuple):
                combo.addItem(item[0], item[1])
            else:
                combo.addItem(item)
        return combo

    def _double_spin(self, minimum: float, maximum: float, decimals: int, step: float) -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setDecimals(decimals)
        spin.setSingleStep(step)
        spin.setMinimumHeight(scaled(30))
        spin.setMinimumWidth(scaled(190))
        return spin

    def _int_spin(self, minimum: int, maximum: int, step: int) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setSingleStep(step)
        spin.setMinimumHeight(scaled(30))
        spin.setMinimumWidth(scaled(190))
        return spin

    def _param_group(self, title: str, keys: list[str]) -> QGroupBox:
        group = QGroupBox(title)
        form = QFormLayout(group)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        form.setFormAlignment(Qt.AlignTop)
        form.setHorizontalSpacing(scaled(12))
        form.setVerticalSpacing(scaled(8))
        form.setContentsMargins(scaled(14), scaled(16), scaled(14), scaled(14))
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        for key in keys:
            label, unit = PARAMETER_LABELS[key]
            form.addRow(self._label(label, unit), self.inputs[key])
        return group

    def _build_reference_group(self) -> QGroupBox:
        group = QGroupBox("论文参考参数")
        grid = QGridLayout(group)
        grid.setContentsMargins(scaled(14), scaled(16), scaled(14), scaled(14))
        grid.setHorizontalSpacing(scaled(20))
        grid.setVerticalSpacing(scaled(7))
        grid.addWidget(QLabel("参数"), 0, 0)
        grid.addWidget(QLabel("参考值"), 0, 1)
        keys = [
            "rain_width_km", "freezing_height_km", "rain_top_km", "rain_max", "theta_deg",
            "wavelength_cm", "frequency_ghz", "sigma0_db", "k_a", "k_b", "eta_c", "eta_j",
            "snow_p", "shape_d_km",
        ]
        for row, key in enumerate(keys, start=1):
            label, unit = PARAMETER_LABELS[key]
            value = getattr(PAPER_REFERENCE_PARAMS, key)
            grid.addWidget(QLabel(self._label(label, unit)), row, 0)
            grid.addWidget(QLabel(f"{value:g}"), row, 1)
        note = QLabel("注：Ku/Ka 与体散射参数为首版占位值，需后续按论文或实测资料校准。")
        note.setWordWrap(True)
        grid.addWidget(note, len(keys) + 1, 0, 1, 2)
        return group

    @staticmethod
    def _label(label: str, unit: str) -> str:
        return f"{label} ({unit})" if unit else label

    def _load_params_to_widgets(self):
        for key, widget in self.inputs.items():
            value = getattr(self.params, key)
            if isinstance(widget, QComboBox):
                idx = widget.findData(value)
                if idx < 0:
                    idx = widget.findText(str(value))
                widget.setCurrentIndex(max(idx, 0))
            elif isinstance(widget, QDoubleSpinBox):
                widget.setValue(float(value))
            elif isinstance(widget, QSpinBox):
                widget.setValue(int(value))
            elif isinstance(widget, QCheckBox):
                widget.setChecked(bool(value))

    def _read_params_from_widgets(self) -> SimulationParams:
        data = self.params.to_dict()
        for key, widget in self.inputs.items():
            if isinstance(widget, QComboBox):
                data[key] = widget.currentData() if widget.currentData() is not None else widget.currentText()
            elif isinstance(widget, QDoubleSpinBox):
                data[key] = widget.value()
            elif isinstance(widget, QSpinBox):
                data[key] = widget.value()
            elif isinstance(widget, QCheckBox):
                data[key] = widget.isChecked()
        params = SimulationParams(**data)
        if params.freezing_height_km >= params.rain_top_km:
            params.freezing_height_km = max(0.1, params.rain_top_km - 0.1)
            self.inputs["freezing_height_km"].setValue(params.freezing_height_km)
        if params.horizontal_profile == "triangular":
            params.shape_d_km = params.rain_width_km / 2.0
        if params.horizontal_profile == "rectangular":
            params.shape_d_km = 0.0
        self.params = params
        return params

    def on_band_changed(self, band: str):
        if band != "Custom":
            apply_band_preset(self.params, band)
            for key in ("frequency_ghz", "wavelength_cm", "k_a", "k_b"):
                self.inputs[key].setValue(float(getattr(self.params, key)))

    def set_mode(self, mode: str):
        self.current_mode = mode
        self._update_mode_buttons()
        self.run_current()

    def _update_mode_buttons(self):
        for mode, btn in self.mode_buttons.items():
            active = mode == self.current_mode
            btn.setChecked(active)
            btn.setProperty("active", "true" if active else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def run_current(self):
        try:
            params = self._read_params_from_widgets()
            if self.current_mode == "rainfall":
                self.current_rainfall = generate_rainfall_field(params)
                self.current_result = self.current_rainfall
                plot_rainfall_field(self.figure, self.current_rainfall)
                self._show_table({"xL (km)": params.x_left_km, "xR (km)": params.x_right_km, "最大雨强 (mm/h)": self.current_rainfall.rainfall.max()})
            elif self.current_mode == "nrcs":
                self.current_rainfall = generate_rainfall_field(params)
                self.current_nrcs = compute_nrcs(params, self.current_rainfall)
                self.current_result = self.current_nrcs
                plot_nrcs_curves(self.figure, self.current_nrcs, db=params.output_db)
                self._show_table({
                    "sigma_srf min/max (dB)": f"{self.current_nrcs.sigma_srf_db.min():.3f} / {self.current_nrcs.sigma_srf_db.max():.3f}",
                    "sigma_vol max (dB)": f"{self.current_nrcs.sigma_vol_db.max():.3f}",
                    "sigma_SAR min/max (dB)": f"{self.current_nrcs.sigma_sar_db.min():.3f} / {self.current_nrcs.sigma_sar_db.max():.3f}",
                })
            else:
                self.run_retrieval(params)
            self.canvas.draw_idle()
        except Exception as exc:
            self._error("运行失败", exc)

    def run_retrieval(self, params: SimulationParams):
        if self.imported_nrcs is not None:
            x = self.imported_nrcs["x"].to_numpy()
            sigma = self.imported_nrcs["sigma_sar"].to_numpy()
            original = self.current_rainfall
        else:
            self.current_rainfall = generate_rainfall_field(params)
            self.current_nrcs = compute_nrcs(params, self.current_rainfall)
            x = self.current_nrcs.x
            sigma = self.current_nrcs.sigma_sar_db
            original = self.current_rainfall
        refs = make_reference_curves(params)
        self.current_retrieval = mos_retrieve(x, sigma, params, refs, original)
        self.current_result = self.current_retrieval
        plot_retrieval_result(self.figure, original, self.current_retrieval)
        if abs(params.theta_deg - 30.0) > 1e-6:
            QMessageBox.information(self, "MOS 近似提示", "当前入射角不是 30 deg。论文 MOS 经验系数仍按 30 deg 使用，结果仅供近似参考。")
        self._show_table({
            "反演分布": self.current_retrieval.distribution,
            "xL_hat (km)": self.current_retrieval.x_left_hat,
            "x_min_hat (km)": self.current_retrieval.x_min_hat,
            "w_hat (km)": self.current_retrieval.w_hat,
            "d_hat (km)": self.current_retrieval.d_hat,
            "V0_hat (mm/h)": self.current_retrieval.v0_hat,
            "p_hat": self.current_retrieval.p_hat,
            "RMSE": self.current_retrieval.metrics.get("RMSE"),
            "MAE": self.current_retrieval.metrics.get("MAE"),
            "R": self.current_retrieval.metrics.get("R"),
        })

    def _show_table(self, values: dict[str, object]):
        self.result_table.setRowCount(len(values))
        for row, (key, value) in enumerate(values.items()):
            self.result_table.setItem(row, 0, QTableWidgetItem(str(key)))
            if isinstance(value, float):
                text = f"{value:.6g}"
            else:
                text = str(value)
            self.result_table.setItem(row, 1, QTableWidgetItem(text))

    def reset_params(self):
        self.params = SimulationParams()
        self.imported_nrcs = None
        self._load_params_to_widgets()
        self.run_current()

    def import_nrcs_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入 NRCS CSV", str(Path.cwd()), "CSV Files (*.csv)")
        if not path:
            return
        try:
            self.imported_nrcs = load_nrcs_csv(path)
            self.current_mode = "retrieval"
            self._update_mode_buttons()
            self.run_current()
            QMessageBox.information(self, "导入成功", f"已导入 {len(self.imported_nrcs)} 行 NRCS 数据。")
        except Exception as exc:
            self._error("导入失败", exc)

    def save_image_result(self):
        if self.current_result is None:
            QMessageBox.warning(self, "无结果", "请先运行一个功能。")
            return
        path, _ = QFileDialog.getSaveFileName(self, "保存图片", str(Path.cwd() / "sar_rainfall_result.png"), "PNG Image (*.png)")
        if not path:
            return
        if not path.lower().endswith(".png"):
            path = f"{path}.png"
        try:
            export_result(self.current_result, self.figure, path, "png")
            QMessageBox.information(self, "保存成功", f"图片已保存到：\n{path}")
        except Exception as exc:
            self._error("保存图片失败", exc)

    def export_csv_result(self):
        if self.current_result is None:
            QMessageBox.warning(self, "无结果", "请先运行一个功能。")
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出 CSV", str(Path.cwd() / "sar_rainfall_result.csv"), "CSV File (*.csv)")
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path = f"{path}.csv"
        try:
            export_result(self.current_result, self.figure, path, "csv")
            QMessageBox.information(self, "导出成功", f"CSV 已保存到：\n{path}")
        except Exception as exc:
            self._error("导出 CSV 失败", exc)

    def save_result(self):
        if self.current_result is None:
            QMessageBox.warning(self, "无结果", "请先运行一个功能。")
            return
        filters = "PNG Image (*.png);;CSV File (*.csv);;Excel File (*.xlsx)"
        path, selected = QFileDialog.getSaveFileName(self, "保存结果", str(Path.cwd() / "sar_rainfall_result.png"), filters)
        if not path:
            return
        suffix = Path(path).suffix.lower()
        if suffix == ".png":
            fmt = "png"
        elif suffix == ".csv":
            fmt = "csv"
        elif suffix == ".xlsx":
            fmt = "xlsx"
        else:
            fmt = "png" if "PNG" in selected else ("csv" if "CSV" in selected else "xlsx")
            path = f"{path}.{fmt if fmt != 'xlsx' else 'xlsx'}"
        try:
            export_result(self.current_result, self.figure, path, fmt)
            QMessageBox.information(self, "保存成功", f"结果已保存到：\n{path}")
        except Exception as exc:
            self._error("保存失败", exc)

    def _error(self, title: str, exc: Exception):
        detail = "".join(traceback.format_exception_only(type(exc), exc)).strip()
        QMessageBox.critical(self, title, detail)
