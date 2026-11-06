"""Gráficos con pyqtgraph: serie e histograma, envolvente, correlograma de la ACF y mapa de la IACF.

Todo el eje temporal es `s`, el centro de la ventana, medido desde el comienzo del tramo analizado (como las series de
`analysis.py`). Las escalas logarítmicas se resuelven acá: los valores se dibujan como log10 y el eje rotula los valores
originales, así las líneas, el histograma y los marcadores usan todos la misma coordenada.
"""
from functools import partial

import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QPainterPath, QPen
from PyQt6.QtWidgets import QGraphicsPathItem, QHBoxLayout, QSlider, QSplitter, QVBoxLayout, QWidget

from . import theme
from .formatting import GROUP_LABELS, LOG_PARAMS, MINUS, PARAMS, axis_title, fmt_number, fmt_param, fmt_stat, unit_of
from .widgets import NumberEdit, Segmented, label

MAX_POINTS = 2500  # puntos por serie con marcadores; las curvas se decimán solas con el zoom
FRAME_AXIS = "s, centro de la ventana [s]"
TICK_PT = theme.FONT_SMALL_PT
AXIS_WIDTH = 54


def setup_pyqtgraph():
    pg.setConfigOptions(antialias=True, background=theme.SURFACE, foreground=theme.AXIS, imageAxisOrder="col-major")


def _decimal(strings):
    return [s.replace(".", ",").replace("-", MINUS) for s in strings]


class DecimalAxis(pg.AxisItem):
    """Eje con coma decimal, sin prefijos automáticos y con la fuente de la aplicación."""

    def __init__(self, orientation, **kw):
        super().__init__(orientation, **kw)
        style_axis(self)

    def tickStrings(self, values, scale, spacing):
        return _decimal(super().tickStrings(values, scale, spacing))

    def logTickStrings(self, values, scale, spacing):
        """Las décadas se rotulan; las subdivisiones 2 y 5 también si entran pocas décadas."""
        out = []
        span = (max(values) - min(values)) if len(values) else 0
        for v in values:
            value = 10.0 ** v
            mantissa = value / 10.0 ** np.floor(v + 1e-9)
            decade = abs(mantissa - 1) < 1e-6
            minor = span < 2.2 and (abs(mantissa - 2) < 1e-6 or abs(mantissa - 5) < 1e-6)
            out.append(f"{value:g}" if decade or minor else "")
        return _decimal(out)


def style_axis(axis):
    axis.enableAutoSIPrefix(False)
    axis.setPen(pg.mkPen(theme.AXIS, width=1))
    axis.setTextPen(pg.mkPen(theme.AXIS))
    axis.setTickFont(theme.base_font(TICK_PT))
    axis.setStyle(tickLength=4, tickTextOffset=3)


def set_axis_label(axis, text):
    axis.setLabel(text, **{"color": theme.AXIS, "font-size": f"{theme.FONT_HEADER_PT}pt", "font-family": theme.FONT_FAMILY})


def add_plot(layout, row, col, x_label=None, y_label=None, log_y=False, rowspan=1, colspan=1):
    """Agrega un gráfico a un GraphicsLayoutWidget con el estilo común."""
    plot = layout.addPlot(row=row, col=col, rowspan=rowspan, colspan=colspan,
                          axisItems={"left": DecimalAxis("left"), "bottom": DecimalAxis("bottom")})
    plot.setMenuEnabled(False)
    plot.hideButtons()
    plot.showGrid(x=True, y=True, alpha=theme.GRID_ALPHA)
    vb = plot.getViewBox()
    vb.setBorder(pg.mkPen(theme.LINE))
    vb.setDefaultPadding(0.02)
    left, bottom = plot.getAxis("left"), plot.getAxis("bottom")
    left.setWidth(AXIS_WIDTH)
    if log_y:
        left.setLogMode(False, True)
    if y_label:
        set_axis_label(left, y_label)
    if x_label:
        set_axis_label(bottom, x_label)
    else:
        bottom.setStyle(showValues=False, tickLength=0)
        bottom.setHeight(6)
    plot.layout.setContentsMargins(2, 3, 6, 2)
    return plot


def new_layout():
    glw = pg.GraphicsLayoutWidget()
    glw.ci.layout.setContentsMargins(2, 2, 2, 2)
    glw.ci.layout.setSpacing(2)
    glw.setBackground(theme.SURFACE)
    return glw


def dots(plot, color=theme.CURVE, size=3, symbol="o", hollow=False):
    pen = pg.mkPen(color, width=1) if hollow else None
    brush = None if hollow else pg.mkBrush(color)
    item = plot.plot([], [], pen=None, symbol=symbol, symbolSize=size, symbolPen=pen, symbolBrush=brush, antialias=True)
    return item


def curve(plot, color=theme.CURVE, width=1.0):
    item = plot.plot([], [], pen=pg.mkPen(color, width=width), connect="finite", antialias=True)
    item.setClipToView(True)
    item.setDownsampling(auto=True, method="peak")
    return item


def cursor(plot):
    line = pg.InfiniteLine(angle=90, pen=pg.mkPen(theme.ACCENT, width=1))
    line.setZValue(20)
    plot.addItem(line, ignoreBounds=True)
    return line


def thin(x, y, maximum=MAX_POINTS):
    """Quita puntos parejo si una serie de marcadores es demasiado larga."""
    if x.size <= maximum:
        return x, y
    stride = int(np.ceil(x.size / maximum))
    return x[::stride], y[::stride]


def log_values(v):
    """log10 de los valores positivos; el resto queda NaN."""
    v = np.asarray(v, float)
    out = np.full(v.shape, np.nan)
    good = np.isfinite(v) & (v > 0)
    out[good] = np.log10(v[good])
    return out


def finite_range(values, pad=0.05, fallback=(0.0, 1.0)):
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return fallback
    lo, hi = float(v.min()), float(v.max())
    if hi <= lo:
        d = abs(lo) * 0.05 or 0.5
        return lo - d, hi + d
    d = (hi - lo) * pad
    return lo - d, hi + d


def colormap():
    return pg.ColorMap([0.0, 0.5, 1.0], [QColor(theme.EAR_L), QColor(theme.SURFACE), QColor(theme.EAR_R)])


def add_colorbar(plot, image, title, levels=(-1.0, 1.0)):
    bar = pg.ColorBarItem(values=levels, colorMap=colormap(), label=None, interactive=False, width=12, colorMapMenu=False,
                          limits=None, rounding=0.1)
    axis = bar.getAxis("right")
    style_axis(axis)
    axis.tickStrings = lambda values, scale, spacing: _decimal(pg.AxisItem.tickStrings(axis, values, scale, spacing))
    set_axis_label(axis, title)
    bar.setImageItem(image, insert_in=plot)
    return bar


class SeriesHistogram(QWidget):
    """Serie de un parámetro en el tiempo, con P10, mediana y P90, y a su lado el histograma con el mismo eje vertical."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.title = label("", "plotTitle")
        self.title.setTextFormat(Qt.TextFormat.RichText)
        self.glw = new_layout()
        self.series = add_plot(self.glw, 0, 0, x_label=FRAME_AXIS)
        self.hist = add_plot(self.glw, 0, 1, x_label="Cuadros")
        self.hist.hideAxis("left")
        self.hist.setYLink(self.series)
        self.hist.setMouseEnabled(x=False, y=True)
        self.glw.ci.layout.setColumnStretchFactor(0, 5)
        self.glw.ci.layout.setColumnStretchFactor(1, 1)
        self.curves = [curve(self.series, theme.CURVE), curve(self.series, theme.EAR_R)]
        self.bars = [self._hist_item(), self._hist_item()]
        self.lines = {}
        for stat, name, style in (("p90", "P90", Qt.PenStyle.DashLine), ("median", "Mediana", Qt.PenStyle.SolidLine),
                                  ("p10", "P10", Qt.PenStyle.DashLine)):
            pen = pg.mkPen(theme.ACCENT, width=1, style=style)
            anchor = (1, 0) if stat == "p10" else (1, 1)
            line = pg.InfiniteLine(angle=0, pen=pen, label=name,
                                   labelOpts=dict(position=0.995 if stat != "median" else 0.93, color=theme.ACCENT, movable=False,
                                                  anchors=[anchor, anchor]))
            line.label.setFont(theme.base_font(TICK_PT))
            line.setZValue(10)
            self.series.addItem(line, ignoreBounds=True)
            twin = pg.InfiniteLine(angle=0, pen=pen)
            twin.setZValue(10)
            self.hist.addItem(twin, ignoreBounds=True)
            self.lines[stat] = (line, twin)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(self.title)
        layout.addWidget(self.glw, 1)
        self._x = None
        self._y = (0.0, 1.0)

    def _hist_item(self):
        item = QGraphicsPathItem()
        item.setPen(QPen(Qt.PenStyle.NoPen))
        self.hist.addItem(item, ignoreBounds=True)
        return item

    def clear(self):
        for c in self.curves:
            c.setData([], [])
        for b in self.bars:
            b.setPath(QPainterPath())
        self.title.setText("")

    def show_parameter(self, result, wr, group, key):
        """Dibuja la serie del parámetro `key` del grupo `group` ("L", "R", "LR" o "IACF")."""
        param = PARAMS[key]
        unit = unit_of(key, result)
        is_log = key in LOG_PARAMS
        stats = wr.summary[group][key]
        if group == "IACF":
            traces = [(wr.iacf["s_s"], wr.iacf[key], theme.CURVE)]
        elif group == "LR":
            traces = [(wr.acf["L"]["s_s"], wr.acf["L"][key], theme.EAR_L), (wr.acf["R"]["s_s"], wr.acf["R"][key], theme.EAR_R)]
        else:
            traces = [(wr.acf[group]["s_s"], wr.acf[group][key], theme.CURVE)]

        axis = self.series.getAxis("left")
        axis.setLogMode(False, is_log)
        set_axis_label(axis, axis_title(param.symbol, unit) + (" (log)" if is_log else ""))
        axis.setToolTip(param.description)
        to_axis = log_values if is_log else (lambda v: np.asarray(v, float))

        values = []
        xs = []
        for i, c in enumerate(self.curves):
            if i < len(traces):
                x, y, color = traces[i]
                shown = to_axis(y)
                c.setData(x, shown)
                c.setPen(pg.mkPen(color, width=1))
                c.setVisible(True)
                values.append(shown)
                xs.append(x)
            else:
                c.setData([], [])
                c.setVisible(False)
        self._draw_histogram(values, traces)

        for stat, (line, twin) in self.lines.items():
            v = stats[stat]
            shown = float(to_axis(np.array([v]))[0]) if v is not None else np.nan
            visible = np.isfinite(shown)
            line.setVisible(bool(visible))
            twin.setVisible(bool(visible))
            if visible:
                line.setPos(shown)
                twin.setPos(shown)

        where = GROUP_LABELS[group]
        numbers = f"Mediana {fmt_stat(key, 'median', stats['median'])} · P10 {fmt_stat(key, 'p10', stats['p10'])} · P90 {fmt_stat(key, 'p90', stats['p90'])}"
        if unit:
            numbers += f" {unit}"
        note = ""
        if group == "LR":
            note = (f" <span style='font-weight:400;color:{theme.TEXT_2}'>· líneas: promedio de los estadísticos de </span>"
                    f"<span style='color:{theme.EAR_L}'>L</span>"
                    f"<span style='font-weight:400;color:{theme.TEXT_2}'> y </span><span style='color:{theme.EAR_R}'>R</span>")
        self.title.setText(f"{param.symbol} · {where}"
                           f" <span style='font-weight:400;color:{theme.TEXT_2}'>· {numbers}</span>{note}")
        self.title.setToolTip(param.description)
        self._x = (float(min(x[0] for x in xs)), float(max(x[-1] for x in xs))) if xs and all(x.size for x in xs) else None
        lows = [finite_range(v) for v in values]
        self._y = (min(a for a, _ in lows), max(b for _, b in lows))
        self.reset_view()

    def _draw_histogram(self, values, traces):
        finite = [v[np.isfinite(v)] for v in values]
        everything = np.concatenate(finite) if finite else np.empty(0)
        top = 1
        for i, bar in enumerate(self.bars):
            path = QPainterPath()
            if i < len(finite) and everything.size and finite[i].size:
                n_bins = int(np.clip(np.sqrt(everything.size / len(finite)), 8, 40))
                low, high = float(everything.min()), float(everything.max())
                counts, edges = np.histogram(finite[i], bins=n_bins, range=(low, high) if high > low else None)
                for c, a, b in zip(counts, edges[:-1], edges[1:]):
                    if c > 0:
                        path.addRect(QRectF(0.0, float(a), float(c), float(b - a)))
                top = max(top, int(counts.max()))
                color = QColor(theme.HIST_FILL if len(traces) == 1 else traces[i][2])
                if len(traces) > 1:
                    color.setAlpha(110)
                bar.setBrush(QBrush(color))
            bar.setPath(path)
        self.hist.setXRange(0, top * 1.05, padding=0)

    def reset_view(self):
        if self._x:
            self.series.setXRange(*self._x, padding=0.01)
        self.series.setYRange(*self._y, padding=0)


class SignalView(QWidget):
    """Envolvente de cada oído: mínimos y máximos por intervalo, con la misma escala vertical."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.caption = label("", "caption")
        self.glw = new_layout()
        self.plots = {}
        self.items = {}
        for row, (ear, color, name) in enumerate((("L", theme.EAR_L, "izquierdo"), ("R", theme.EAR_R, "derecho"))):
            plot = add_plot(self.glw, row, 0, x_label="Tiempo desde el comienzo del tramo [s]" if ear == "R" else None)
            plot.setTitle(None)
            low = plot.plot([], [], pen=pg.mkPen(color, width=0.6), antialias=True)
            high = plot.plot([], [], pen=pg.mkPen(color, width=0.6), antialias=True)
            fill_color = QColor(color)
            fill_color.setAlpha(170)
            fill = pg.FillBetweenItem(low, high, brush=QBrush(fill_color), pen=pg.mkPen(None))
            plot.addItem(fill)
            self.plots[ear] = plot
            self.items[ear] = (low, high, fill)
            plot.getAxis("left").setToolTip(f"Oído {name}")
        self.plots["L"].setXLink(self.plots["R"])
        self.plots["L"].setYLink(self.plots["R"])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)
        layout.addWidget(self.caption)
        layout.addWidget(self.glw, 1)
        self.t = None
        self._range = None

    def set_result(self, result):
        # envelope_t está en tiempo del archivo y las series en tiempo del tramo: acá se lleva todo al tramo.
        t = np.asarray(result.envelope_t, float) - result.segment_s[0]
        self.t = t
        peak = 0.0
        mono = result.mono
        self.plots["R"].setVisible(not mono)
        bottom = self.plots["L"].getAxis("bottom")  # en mono el gráfico de arriba es el único y lleva el eje de tiempo
        if mono:
            bottom.setStyle(showValues=True, tickLength=-5)
            bottom.setHeight(None)
            set_axis_label(bottom, "Tiempo desde el comienzo del tramo [s]")
        else:
            bottom.setStyle(showValues=False, tickLength=0)
            bottom.showLabel(False)
            bottom.setHeight(6)
        for slot, ear, word in ((("L", "M", "Canal único"),) if mono else (("L", "L", "Oído izquierdo"), ("R", "R", "Oído derecho"))):
            lo, hi = result.envelope[ear]
            low, high, _ = self.items[slot]
            low.setData(t, lo)
            high.setData(t, hi)
            peak = max(peak, float(np.max(np.abs(lo))), float(np.max(np.abs(hi))))
            unit = "Pa" if result.calibrated else "relativa a 1"
            axis = self.plots[slot].getAxis("left")
            set_axis_label(axis, f"{word} [{unit}]" if result.calibrated else f"{word} ({unit})")
            axis.setToolTip(word)
        self._range = ((float(t[0]), float(t[-1])), peak * 1.05 or 1.0)
        if result.calibrated:
            self.caption.setText("Envolvente de presión: mínimos y máximos por intervalo, con la calibración aplicada, antes de ponderar.")
        else:
            self.caption.setText("Envolvente de amplitud relativa al fondo de escala del WAV (sin calibrar), antes de ponderar.")
        self.reset_view()

    def reset_view(self):
        if self._range:
            (a, b), peak = self._range
            self.plots["L"].setXRange(a, b, padding=0.005)
            self.plots["L"].setYRange(-peak, peak, padding=0)


class FrameExplorer(QWidget):
    """Base de las pestañas ACF e IACF: mapa, serie de factores a la derecha y detalle del cuadro elegido a la izquierda."""

    MAP_LABEL = ""
    DETAIL_MODES = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.result = self.wr = None
        self.frames = None  # índices de cuadros guardados
        self.frame_index = 0
        self.frame_x = None
        self.cursors = []

        self.limit_edit = NumberEdit(self.DEFAULT_LIMIT, width=60)
        self.limit_edit.setToolTip(self.LIMIT_TIP)
        self.limit_edit.editingFinished.connect(self._limit_changed)
        self.limit_error = label("", "errorText")

        self.map_glw = new_layout()
        self.map_plot = add_plot(self.map_glw, 0, 0, x_label=FRAME_AXIS, y_label="τ [ms]")
        self.image = pg.ImageItem(axisOrder="col-major")
        self.image.setAutoDownsample(True)
        self.map_plot.addItem(self.image)
        self.color_bar = add_colorbar(self.map_plot, self.image, self.COLOR_LABEL, (-self.COLOR_MAX, self.COLOR_MAX))
        self.cursors.append(cursor(self.map_plot))

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setMinimum(0)
        self.slider.setMaximum(0)
        self.slider.setSingleStep(1)
        self.slider.setPageStep(10)
        self.slider.setToolTip("Cuadro a detallar. También se elige con un clic sobre el mapa o las series.")
        self.slider.valueChanged.connect(self.set_frame)
        self.frame_label = label("", "secondary")
        self.frame_label.setMinimumWidth(170)
        self.frame_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.detail_title = label(self.DETAIL_TITLE, "strong")
        self.values_label = label("", "secondary")
        self.values_label.setTextFormat(Qt.TextFormat.PlainText)
        self.values_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.detail_glw = new_layout()
        self.detail = add_plot(self.detail_glw, 0, 0, x_label="τ [ms]", y_label=self.DETAIL_LABEL)
        self.detail_curve = self.detail.plot([], [], pen=pg.mkPen(theme.CURVE, width=1), antialias=True)
        self.detail_curve.setClipToView(True)
        self.detail_curve.setDownsampling(auto=True, method="peak")

        self.series_glw = new_layout()
        self.series_plots = {}

        self.limit_row = QHBoxLayout()
        self.limit_row.setSpacing(6)
        self.limit_row.addWidget(label(self.LIMIT_LABEL))
        self.limit_row.addWidget(self.limit_edit)
        self.limit_row.addWidget(self.limit_error)
        self.limit_row.addStretch(1)

        slider_row = QHBoxLayout()
        slider_row.setSpacing(8)
        slider_row.addWidget(label("Cuadro"))
        slider_row.addWidget(self.slider, 1)
        slider_row.addWidget(self.frame_label)

        self.detail_row = QHBoxLayout()
        self.detail_row.setSpacing(8)
        self.detail_row.addWidget(self.detail_title)
        self.detail_row.addStretch(1)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(8, 6, 4, 4)
        left_layout.setSpacing(4)
        left_layout.addLayout(self.limit_row)
        left_layout.addWidget(self.map_glw, 5)
        left_layout.addLayout(slider_row)
        left_layout.addLayout(self.detail_row)
        left_layout.addWidget(self.values_label)
        left_layout.addWidget(self.detail_glw, 5)

        right = QWidget()
        self.right_layout = QVBoxLayout(right)
        self.right_layout.setContentsMargins(4, 6, 8, 4)
        self.right_layout.setSpacing(4)
        self.series_caption = label("", "caption")
        self.series_caption.setTextFormat(Qt.TextFormat.RichText)
        self.series_caption.setWordWrap(True)
        self.right_layout.addWidget(self.series_caption)
        self.right_layout.addWidget(self.series_glw, 1)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(left)
        self.splitter.addWidget(right)
        self.splitter.setStretchFactor(0, 5)
        self.splitter.setStretchFactor(1, 4)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(1)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)
        self.main_layout.addWidget(self.splitter, 1)

        self.map_glw.scene().sigMouseClicked.connect(partial(self._clicked, (self.map_plot,)))
        self.series_glw.scene().sigMouseClicked.connect(self._clicked_series)
        self.limit = self.DEFAULT_LIMIT

    # --- construcción de series ----------------------------------------------------------------

    def _add_series(self, key, title, tooltip, last=False, log=False):
        row = len(self.series_plots)
        plot = add_plot(self.series_glw, row, 0, x_label=FRAME_AXIS if last else None, y_label=title, log_y=log)
        plot.getAxis("left").setToolTip(tooltip)
        if self.series_plots:
            plot.setXLink(next(iter(self.series_plots.values())))
        else:
            self.map_plot.setXLink(plot)
        self.series_plots[key] = plot
        self.cursors.append(cursor(plot))
        return plot

    # --- interacción ---------------------------------------------------------------------------

    def _clicked_series(self, event):
        self._clicked(tuple(self.series_plots.values()), event)

    def _clicked(self, plots, event):
        if event.button() != Qt.MouseButton.LeftButton or self.frames is None:
            return
        pos = event.scenePos()
        for plot in plots:
            vb = plot.getViewBox()
            if vb.sceneBoundingRect().contains(pos):
                self.select_time(vb.mapSceneToView(pos).x())
                return

    def select_time(self, x):
        """Elige el cuadro guardado más cercano a x [s]."""
        if self.frames is None or self.frames.size == 0:
            return
        i = int(np.argmin(np.abs(self.frame_x[self.frames] - x)))
        self.slider.setValue(i)

    def set_frame(self, i):
        if self.frames is None or self.frames.size == 0:
            return
        self.frame_index = int(np.clip(i, 0, self.frames.size - 1))
        if self.slider.value() != self.frame_index:
            self.slider.setValue(self.frame_index)
        frame = int(self.frames[self.frame_index])
        x = float(self.frame_x[frame])
        for line in self.cursors:
            line.setPos(x)
        self.frame_label.setText(f"{self.frame_index + 1} de {self.frames.size} · s = {fmt_number(x, 2)} s")
        self._update_detail(frame)

    def _limit_changed(self):
        try:
            value = self.limit_edit.value()
            if not 0 < value <= self.LIMIT_MAX:
                raise ValueError
        except ValueError:
            self.limit_edit.set_error(True, f"Escribí un valor entre 0 y {self.LIMIT_MAX:g} ms.")
            self.limit_error.setText(f"Entre 0 y {self.LIMIT_MAX:g} ms")
            return
        self.limit_error.setText("")
        self.limit = value
        self._apply_limit()

    def _set_map(self, matrix, frame_times, tau_ms):
        n = frame_times.size
        dt = float(frame_times[1] - frame_times[0]) if n > 1 else 1.0
        dtau = float(tau_ms[1] - tau_ms[0]) if tau_ms.size > 1 else 1.0
        self.image.setImage(matrix, autoLevels=False, levels=(-self.COLOR_MAX, self.COLOR_MAX))
        self.image.setRect(QRectF(float(frame_times[0]) - dt / 2, float(tau_ms[0]) - dtau / 2,
                                  dt * n if n > 1 else 1.0, dtau * tau_ms.size))
        self.color_bar.setLevels((-self.COLOR_MAX, self.COLOR_MAX))

    def reset_view(self):
        self._apply_limit()
        if self.frames is not None and self.frame_x.size:
            self.map_plot.setXRange(float(self.frame_x[0]), float(self.frame_x[-1]), padding=0.01)
        for plot in self.series_plots.values():
            plot.enableAutoRange(axis="y")


class AcfView(FrameExplorer):
    DEFAULT_LIMIT = 25.0
    LIMIT_MAX = 2000.0
    LIMIT_LABEL = "Límite de τ [ms]"
    LIMIT_TIP = "Hasta qué retardo se muestran el correlograma y el detalle"
    COLOR_LABEL = "φ"
    COLOR_MAX = 0.3  # φ en señales reales rara vez pasa de 0,4 fuera del origen; con ±1 el mapa queda en blanco
    DETAIL_TITLE = "NACF del cuadro"
    DETAIL_LABEL = "φ(τ)"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ear = "L"
        self.mode = Segmented((("lin", "Lineal"), ("db", "dB")))
        self.mode.setToolTip("Lineal: φ(τ). dB: 10·log10|φ(τ)|, con la recta de regresión de τe y la línea de −10 dB.")
        self.mode.changed.connect(lambda _: self._mode_changed())
        self.detail_row.addWidget(self.mode)

        p = PARAMS
        self._add_series("tau1", "τ1 [ms]", p["tau1_ms"].description)
        self._add_series("phi1", "φ1", p["phi1"].description)
        self._add_series("wphi", "Wφ(0) [ms]", p["wphi0_ms"].description)
        self._add_series("taue", "τe [ms] (log)", p["taue_ms"].description, last=True, log=True)
        self.items = {
            "tau1": dots(self.series_plots["tau1"]),
            "phi1": dots(self.series_plots["phi1"]),
            "wphi": dots(self.series_plots["wphi"]),
            "good": dots(self.series_plots["taue"], theme.CURVE, 4),
            "weak": dots(self.series_plots["taue"], theme.CURVE_2, 5, hollow=True),
            "direct": dots(self.series_plots["taue"], theme.EAR_R, 5, symbol="t1"),
        }

        # marcas del detalle
        self.peak_marker = dots(self.detail, theme.EAR_R, 7, symbol="o")
        self.peak_text = self._text()
        self.ten_db = pg.InfiniteLine(angle=0, pos=-10, pen=pg.mkPen(theme.CURVE_2, width=1, style=Qt.PenStyle.DashLine),
                                      label=f"{MINUS}10 dB", labelOpts=dict(position=0.995, color=theme.TEXT_2, movable=False,
                                                                            anchors=[(1, 1), (1, 1)]))
        self.ten_db.label.setFont(theme.base_font(TICK_PT))
        self.detail.addItem(self.ten_db, ignoreBounds=True)
        self.reg_line = self.detail.plot([], [], pen=pg.mkPen(theme.ACCENT, width=1.4), antialias=True)
        self.taue_marker = dots(self.detail, theme.ACCENT, 8, symbol="d")
        self.taue_text = self._text()

    def _text(self):
        t = pg.TextItem("", color=theme.TEXT, anchor=(0, 1), fill=QColor(255, 255, 255, 215))
        t.setFont(theme.base_font(TICK_PT))
        self.detail.addItem(t, ignoreBounds=True)
        t.setZValue(30)
        return t

    def set_data(self, result, wr, ear):
        keep_time = float(self.frame_x[self.frames[self.frame_index]]) if self.frames is not None and self.frames.size else None
        self.result, self.wr, self.ear = result, wr, ear
        s = wr.acf[ear]
        self.frames = np.asarray(wr.nacf_frames)
        self.frame_x = np.asarray(s["s_s"], float)
        frame_times = self.frame_x[self.frames]
        self._set_map(wr.nacf[ear], frame_times, np.asarray(wr.tau_ms, float))

        x = self.frame_x
        self.items["tau1"].setData(*thin(x, s["tau1_ms"]))
        self.items["phi1"].setData(*thin(x, s["phi1"]))
        self.items["wphi"].setData(*thin(x, s["wphi0_ms"]))
        te, R = np.asarray(s["taue_ms"], float), np.asarray(s["taue_R"], float)
        shown = log_values(te)
        r_min = result.config.r_min
        if result.config.taue_method == "kato":
            kato = np.isfinite(np.asarray(s["taue_kato_ms"], float))
            masks = (("good", kato), ("weak", np.zeros_like(kato)), ("direct", ~kato))
            caption = (f"<span style='color:{theme.CURVE}'>●</span> τe Kato &nbsp; "
                       f"<span style='color:{theme.EAR_R}'>▲</span> directo (φ &lt; 0,1)")
        else:
            masks = (("good", R >= r_min), ("weak", (R > 0) & (R < r_min)), ("direct", R == 0))
            caption = (f"<span style='color:{theme.CURVE}'>●</span> τe con R ≥ {fmt_number(r_min, 2)} &nbsp; "
                       f"<span style='color:{theme.CURVE_2}'>○</span> R &lt; {fmt_number(r_min, 2)} &nbsp; "
                       f"<span style='color:{theme.EAR_R}'>▲</span> directo (φ &lt; 0,1)")
        for key, mask in masks:
            self.items[key].setData(*thin(x[mask], shown[mask]))
        self.series_caption.setText(caption)
        self.slider.blockSignals(True)
        self.slider.setMaximum(self.frames.size - 1)
        self.slider.blockSignals(False)
        self.reset_view()
        if keep_time is not None:
            self.select_time(keep_time)
        self.set_frame(self.slider.value())

    def _apply_limit(self):
        if self.wr is None:
            return
        tau_end = float(self.wr.tau_ms[-1])
        self.map_plot.setYRange(0, min(self.limit, tau_end), padding=0)
        self.detail.setXRange(0, self.limit, padding=0)

    def _mode_changed(self):
        if self.frames is None:
            return
        self._update_detail(int(self.frames[self.frame_index]))

    def _update_detail(self, frame):
        wr, ear = self.wr, self.ear
        s = wr.acf[ear]
        phi = np.asarray(wr.nacf[ear][self.frame_index], float)
        tau = np.asarray(wr.tau_ms, float)
        t1, p1 = float(s["tau1_ms"][frame]), float(s["phi1"][frame])
        te, R = float(s["taue_ms"][frame]), float(s["taue_R"][frame])
        slope, intercept = float(s["taue_slope"][frame]), float(s["taue_intercept"][frame])
        delta = float(s["delta_ms"][frame])
        wphi = float(s["wphi0_ms"][frame])
        direct = R == 0
        db = self.mode.value() == "db"
        method = "directo, φ < 0,1" if direct else f"R = {fmt_number(R, 3)}, Δ = {fmt_number(delta, 0)} ms"
        if self.result.config.taue_method == "kato":  # la recta guardada es la de Sato: en este modo no se dibuja
            direct = not np.isfinite(float(s["taue_kato_ms"][frame]))
            method = "directo, φ < 0,1" if direct else "Kato"
            slope = intercept = float("nan")
        te_text = f"{fmt_param('taue_ms', te)} ms"
        self.values_label.setText(f"τ1 = {fmt_param('tau1_ms', t1)} ms · φ1 = {fmt_param('phi1', p1)} · "
                                  f"Wφ(0) = {fmt_param('wphi0_ms', wphi)} ms · τe = {te_text} ({method})")
        if db:
            y = 10 * np.log10(np.maximum(np.abs(phi), 1e-12))
            set_axis_label(self.detail.getAxis("left"), "10·log10|φ(τ)| [dB]")
            self.detail.setYRange(-30, 1.5, padding=0)
        else:
            y = phi
            set_axis_label(self.detail.getAxis("left"), "φ(τ)")
            self.detail.setYRange(-1, 1.05, padding=0)
        self.detail_curve.setData(tau, y)

        has_peak = np.isfinite(t1) and np.isfinite(p1)
        if has_peak:
            peak_y = 10 * np.log10(max(abs(p1), 1e-12)) if db else p1
            self.peak_marker.setData([t1], [peak_y])
            self.peak_text.setText(f"τ1 = {fmt_param('tau1_ms', t1)} ms, φ1 = {fmt_param('phi1', p1)}")
            self.peak_text.setPos(t1, peak_y)
        else:
            self.peak_marker.setData([], [])
        self.peak_text.setVisible(bool(has_peak))

        self.ten_db.setVisible(db)
        has_taue = db and np.isfinite(te) and te > 0
        if has_taue:
            self.taue_marker.setData([te], [-10.0])
            self.taue_text.setText(f"τe = {te_text}")
            self.taue_text.setAnchor((1, 0) if te > 0.6 * self.limit else (0, 0))
            self.taue_text.setPos(te, -10.0)
        else:
            self.taue_marker.setData([], [])
        self.taue_text.setVisible(bool(has_taue))
        if db and not direct and np.isfinite(slope) and np.isfinite(intercept):
            end = max(self.limit, te if np.isfinite(te) else 0.0)
            tt = np.array([0.0, min(end, self.LIMIT_MAX)])
            self.reg_line.setData(tt, slope * tt / 1000 + intercept)
        else:
            self.reg_line.setData([], [])


class IacfView(FrameExplorer):
    DEFAULT_LIMIT = 5.0
    LIMIT_MAX = 10.0
    LIMIT_LABEL = "Límite de |τ| [ms]"
    LIMIT_TIP = "Hasta qué retardo, a cada lado, se muestran el mapa y el detalle. La IACF se guarda hasta ±10 ms."
    COLOR_LABEL = "φLR"
    COLOR_MAX = 0.5
    DETAIL_TITLE = "IACF del cuadro"
    DETAIL_LABEL = "φLR(τ)"

    def __init__(self, parent=None):
        super().__init__(parent)
        p = PARAMS
        self._add_series("iacc", "IACC", p["iacc"].description)
        self._add_series("tau", "τIACC [ms]", p["tau_iacc_ms"].description)
        self._add_series("w", "WIACC [ms]", p["wiacc_ms"].description, last=True)
        self.items = {"iacc": dots(self.series_plots["iacc"]), "tau": dots(self.series_plots["tau"]), "w": dots(self.series_plots["w"])}
        self.series_caption.setVisible(False)

        dash = pg.mkPen(theme.TEXT_2, width=1, style=Qt.PenStyle.DashLine)
        self.map_lines = [pg.InfiniteLine(angle=0, pen=dash), pg.InfiniteLine(angle=0, pen=dash)]
        for line in self.map_lines:
            self.map_plot.addItem(line, ignoreBounds=True)
        self.band = pg.LinearRegionItem(values=(-1, 1), orientation="vertical", movable=False,
                                        brush=QBrush(QColor(*theme.BAND_FILL)), pen=pg.mkPen(None))
        self.band.setZValue(-20)
        self.detail.addItem(self.band, ignoreBounds=True)
        self.peak_marker = dots(self.detail, theme.EAR_R, 7)
        self.peak_text = pg.TextItem("", color=theme.TEXT, anchor=(0, 0.5), fill=QColor(255, 255, 255, 215))
        self.peak_text.setFont(theme.base_font(TICK_PT))
        self.peak_text.setZValue(30)
        self.detail.addItem(self.peak_text, ignoreBounds=True)
        self.width_line = self.detail.plot([], [], pen=pg.mkPen(theme.ACCENT, width=2), antialias=True)
        self.width_text = pg.TextItem("", color=theme.ACCENT, anchor=(0, 0), fill=QColor(255, 255, 255, 215))
        self.width_text.setFont(theme.base_font(TICK_PT))
        self.width_text.setZValue(30)
        self.detail.addItem(self.width_text, ignoreBounds=True)

        self.sign_note = label("Convención de signo: τIACC < 0 si se retarda el oído derecho (software de Sato). "
                               "El libro de Soeta usa la contraria. Banda sombreada: ±1 ms.", "caption")
        self.sign_note.setTextFormat(Qt.TextFormat.PlainText)
        self.sign_note.setContentsMargins(8, 3, 8, 4)
        self.sign_note.setWordWrap(True)
        self.main_layout.addWidget(self.sign_note)
        self._y_range = (-1.0, 1.05)

    def set_data(self, result, wr):
        keep_time = float(self.frame_x[self.frames[self.frame_index]]) if self.frames is not None and self.frames.size else None
        self.result, self.wr = result, wr
        s = wr.iacf
        self.frames = np.asarray(wr.iacf_frames)
        self.frame_x = np.asarray(s["s_s"], float)
        tau = np.asarray(wr.iacf_tau_ms, float)
        # Un cuadro en silencio queda sin valor y su fila de la matriz sin inicializar: se enmascara para no dibujar basura.
        matrix = np.array(wr.iacf_matrix, dtype=np.float32, copy=True)
        silent = ~np.isfinite(np.asarray(s["iacc"], float)[self.frames])
        matrix[silent] = np.nan
        self._matrix = matrix
        self._set_map(matrix, self.frame_x[self.frames], tau)
        iad = result.config.max_iad_s * 1000
        self.map_lines[0].setPos(iad)
        self.map_lines[1].setPos(-iad)
        self.band.setRegion((-iad, iad))
        x = self.frame_x
        self.items["iacc"].setData(*thin(x, s["iacc"]))
        self.items["tau"].setData(*thin(x, s["tau_iacc_ms"]))
        self.items["w"].setData(*thin(x, s["wiacc_ms"]))
        self.slider.blockSignals(True)
        self.slider.setMaximum(self.frames.size - 1)
        self.slider.blockSignals(False)
        self.reset_view()
        if keep_time is not None:
            self.select_time(keep_time)
        self.set_frame(self.slider.value())

    def _apply_limit(self):
        if self.wr is None:
            return
        self.map_plot.setYRange(-self.limit, self.limit, padding=0)
        self.detail.setXRange(-self.limit, self.limit, padding=0)
        tau = np.asarray(self.wr.iacf_tau_ms, float)
        visible = self._matrix[:, np.abs(tau) <= self.limit]
        lo, hi = finite_range(visible, pad=0.08, fallback=(-1.0, 1.0))
        self._y_range = (max(lo, -1.05), min(hi, 1.05))
        self.detail.setYRange(*self._y_range, padding=0)

    def _update_detail(self, frame):
        wr = self.wr
        s = wr.iacf
        tau = np.asarray(wr.iacf_tau_ms, float)
        phi = np.asarray(self._matrix[self.frame_index], float)
        iacc, t, w = float(s["iacc"][frame]), float(s["tau_iacc_ms"][frame]), float(s["wiacc_ms"][frame])
        ll = float(s["ll_db"][frame])
        unit = self.result.level_unit
        self.values_label.setText(f"IACC = {fmt_param('iacc', iacc)} · τIACC = {fmt_param('tau_iacc_ms', t)} ms · "
                                  f"WIACC = {fmt_param('wiacc_ms', w)} ms · LL = {fmt_param('ll_db', ll)} {unit}")
        self.detail_curve.setData(tau, phi)
        if np.isfinite(iacc) and np.isfinite(t):
            self.peak_marker.setData([t], [iacc])
            self.peak_text.setText(f"IACC = {fmt_param('iacc', iacc)}")
            self.peak_text.setPos(t, iacc)
            self.peak_text.setVisible(True)
        else:
            self.peak_marker.setData([], [])
            self.peak_text.setVisible(False)
        segment = self._width_segment(tau, phi, iacc, t, w)
        if segment is not None:
            level = 0.9 * iacc
            self.width_line.setData(list(segment), [level, level])
            self.width_text.setText(f"WIACC = {fmt_param('wiacc_ms', w)} ms")
            self.width_text.setPos(segment[1], level)
            self.width_text.setVisible(True)
        else:
            self.width_line.setData([], [])
            self.width_text.setVisible(False)

    @staticmethod
    def _width_segment(tau, phi, iacc, t, w):
        """Dónde dibujar el ancho: centrado entre las muestras que cruzan 0,9·IACC, con el largo que da el resultado."""
        if not (np.isfinite(iacc) and np.isfinite(t) and np.isfinite(w)):
            return None
        peak = int(np.argmin(np.abs(tau - t)))
        threshold = 0.9 * iacc
        left = np.flatnonzero(phi[:peak] < threshold)
        right = np.flatnonzero(phi[peak:] < threshold)
        if left.size == 0 or right.size == 0:
            return None
        center = (tau[left[-1]] + tau[peak + right[0]]) / 2
        return float(center - w / 2), float(center + w / 2)

