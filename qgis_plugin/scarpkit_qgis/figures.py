"""Publication figures from sampled profiles; page and axes dimensions in millimetres."""

from dataclasses import dataclass
from itertools import islice

import numpy as np
from matplotlib import rc_context
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LightSource
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, FuncFormatter
from osgeo import gdal

from .engine import sk

INK = "#174e60"
FAULT = "#984f35"
BAND = "#cce4e2"


@dataclass
class Section:
    title: str
    path: object
    swath: object
    station: float | None = None


@dataclass
class PrintSettings:
    width: float
    height: float
    ratio: float | None
    exaggeration: float
    shared: bool
    dpi: int


def limits(sections):
    extrema = []
    for section in sections:
        s = section.swath
        valid = np.isfinite(s.mean)
        if not valid.any():
            raise ValueError(f"{section.title}: NoData")
        extrema.append((s.min[valid].min(), s.max[valid].max()))
    low, high = np.min(extrema), np.max(extrema)
    tick = max(1, 10 ** np.floor(np.log10(max(1, high - low))) / 2)
    return (
        0,
        max(s.path.length for s in sections),
        tick * np.floor((low - 1) / tick),
        tick * np.ceil((high + 1) / tick),
    )


def dimensions(bounds, opts, max_w, max_h):
    x, y = bounds[1] - bounds[0], bounds[3] - bounds[2]
    unit = (
        1000 / opts.ratio
        if opts.ratio
        else min(max_w / x, max_h / (y * opts.exaggeration))
    )
    w, h = x * unit, y * unit * opts.exaggeration
    if w > max_w + 0.001 or h > max_h + 0.001:
        raise ValueError(f"{w:.1f} × {h:.1f} mm > {max_w:.1f} × {max_h:.1f} mm")
    return w, h, 1000 / unit


def new_page(w, h):
    return Figure(figsize=(w / 25.4, h / 25.4), facecolor="white")


def axes_mm(fig, left, top, w, h):
    fw, fh = fig.get_size_inches() * 25.4
    return fig.add_axes([left / fw, 1 - (top + h) / fh, w / fw, h / fh])


def note(fig, x, y, message, **style):
    w, h = fig.get_size_inches() * 25.4
    fig.text(x / w, 1 - y / h, message, va="top", **style)


def draw_profile(ax, section, bounds, tr, *, color=INK, style="-", label=None):
    s = section.swath
    if s.width > 0:
        ax.fill_between(
            s.distance,
            s.min,
            s.max,
            color=BAND,
            alpha=0.8,
            linewidth=0,
            label=tr("Mín.–máx.") if label is None else "_nolegend_",
        )
    ax.plot(
        s.distance,
        s.mean,
        color=color,
        ls=style,
        lw=1.35,
        label=label or tr("Media" if s.width else "Perfil de línea central"),
    )
    ax.set(xlim=bounds[:2], ylim=bounds[2:], ylabel=tr("Elevación (m)"))
    ax.grid(axis="y", linewidth=0.45, color="#d6dfe0")
    ax.set_axisbelow(True)
    ax.spines[["right", "top"]].set_visible(False)
    ax.tick_params(length=2.5, width=0.6)


def profile_page(items, bounds, opts, tr, dem, step, cursor):
    w, h, ratio = dimensions(bounds, opts, opts.width, opts.height)
    fw = max(165, w + 27)
    swath = len(items) == 1 and items[0].swath.width > 0
    fig = new_page(fw, h + (60 if swath else 48))
    section = items[0]
    single = len(items) == 1
    series = section.station is not None
    title = section.title if single else tr("Transectos superpuestos")
    subtitle = (
        tr("Estación {s:g} m").format(s=section.station) + " · "
        if single and series
        else ""
    )
    subtitle += tr("Ancho {w:g} m · Paso máx. {s:g} m").format(
        w=section.swath.width, s=step
    )
    if swath:
        subtitle += " · " + tr("{n} posiciones").format(n=len(section.swath.distance))
        title += " · " + tr("Perfil de franja (swath)")
    note(fig, 4, 2, title, fontsize=12, weight="bold")
    note(fig, 4, 9, subtitle, fontsize=8)
    ax = axes_mm(fig, (fw - w + 12) / 2, 22, w, h)
    for i, item in enumerate(items):
        draw_profile(
            ax,
            item,
            bounds,
            tr,
            color=INK if single else f"C{i % 10}",
            style=("-", "--", "-.", ":")[i % 4],
            label=None if single else item.title,
        )
    distance_axis(ax, bounds[1], tr)
    if series and single:
        ax.axvline(
            section.path.length / 2,
            color=FAULT,
            lw=0.9,
            ls="--",
            label=tr("Cruce con la traza"),
        )
    if cursor is not None and single:
        s = section.swath
        i = int(np.argmin(abs(s.distance - cursor)))
        ax.axvline(s.distance[i], color="#db7619", lw=0.85)
        ax.plot(s.distance[i], s.mean[i], "o", color="#db7619", ms=3)
        readout = tr(
            "Marca {d:g} m · Media {z:.2f} m · {n}/{total} muestras válidas"
        ).format(
            d=s.distance[i],
            z=s.mean[i],
            n=s.valid_sample_counts[i],
            total=s.requested_samples_per_position,
        )
        note(fig, 4, h + 53, readout, fontsize=8)
    if swath:
        s = section.swath
        full = np.count_nonzero(
            s.valid_sample_counts == s.requested_samples_per_position
        )
        note(
            fig,
            4,
            h + 47,
            tr(
                "Cobertura completa en {n}/{total} posiciones · {count} muestras transversales"
            ).format(
                n=full, total=len(s.distance), count=s.requested_samples_per_position
            ),
            fontsize=7.5,
        )
    if not single or series or section.swath.width:
        ax.legend(
            loc="best", frameon=False, fontsize=7, ncol=max(1, (len(items) + 9) // 10)
        )
    note(fig, 4, h + 42, dem, fontsize=7.5)
    note(
        fig,
        fw - 4,
        h + 42,
        f"H 1:{ratio:,.0f} · EV {opts.exaggeration:g}×",
        ha="right",
        fontsize=7.5,
    )
    return fig


def location_map(ax, items, guide, dataset, band, tr):
    points = np.concatenate([s.path.points for s in items])
    lo, hi = points.min(axis=0), points.max(axis=0)
    extra = np.maximum(hi - lo, (hi - lo).max() * 0.28) * 0.19
    lo, hi = lo - extra, hi + extra
    single_band = gdal.Translate("", dataset, format="VRT", bandList=[band])
    raster = gdal.Warp(
        "",
        single_band,
        format="MEM",
        outputBounds=(*lo, *hi),
        width=450,
        height=max(2, min(1100, round(450 * (hi[1] - lo[1]) / (hi[0] - lo[0])))),
        outputType=gdal.GDT_Float32,
        dstNodata=float("nan"),
        resampleAlg="bilinear",
    )
    if raster is None:
        raise ValueError(tr("No se pudo leer el relieve del DEM."))
    z = raster.ReadAsArray()
    finite = np.isfinite(z)
    if finite.any():
        shaded = LightSource(azdeg=315, altdeg=45).hillshade(
            np.where(finite, z, np.nanmedian(z)),
            dx=(hi[0] - lo[0]) / z.shape[1],
            dy=(hi[1] - lo[1]) / z.shape[0],
        )
        ax.imshow(
            np.ma.masked_where(~finite, shaded),
            cmap="Greys_r",
            vmin=-0.5,
            vmax=1.15,
            extent=[lo[0], hi[0], lo[1], hi[1]],
            origin="upper",
        )
    ax.plot(*guide.points.T, "--", color=FAULT, lw=1.2)
    for item in items:
        p = item.path.points
        ax.plot(*p.T, color=INK, lw=1.25)
        ax.plot(*p[0], "s", ms=2.2, color=INK)
        ax.annotate(
            item.title,
            p[np.argmax(p[:, 0])],
            fontsize=7,
            ha="right",
            va="bottom",
            bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.7),
        )
    ax.set(
        xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]), aspect="equal", xticks=[], yticks=[]
    )
    ax.annotate(
        "N",
        (0.08, 0.95),
        (0.08, 0.83),
        xycoords="axes fraction",
        ha="center",
        arrowprops=dict(arrowstyle="-|>", color="#202a30"),
        fontsize=8,
    )
    scale = items[0].path.xy_to_m
    span = (hi[0] - lo[0]) * scale
    power = 10 ** np.floor(np.log10(span / 3))
    length = max(n * power for n in (1, 2, 5) if n * power <= span / 3)
    x, y = lo + 0.06 * (hi - lo)
    ax.plot([x, x + length / scale], [y, y], color="black", lw=1.4)
    ax.annotate(
        f"{length:g} m",
        (x + length / scale / 2, y),
        xytext=(0, 2),
        textcoords="offset points",
        ha="center",
        fontsize=7,
        bbox=dict(fc="white", ec="none", pad=0.5),
    )
    ax.legend(
        handles=[
            Line2D([], [], color=FAULT, ls="--", label=tr("Traza")),
            Line2D(
                [],
                [],
                color=INK,
                marker="s",
                markevery=[0],
                ms=3,
                label=tr("Transecto · inicio"),
            ),
        ],
        loc="upper left",
        bbox_to_anchor=(0, -0.01),
        borderaxespad=0,
        frameon=False,
        fontsize=7,
    )
    ax.text(0, -0.115, guide.crs.authid(), transform=ax.transAxes, va="top", fontsize=7)


def distance_axis(ax, length, tr):
    if length >= 2000:
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x/1000:g}"))
        ax.set_xlabel(tr("Distancia desde el inicio (km)"))
    else:
        ax.set_xlabel(tr("Distancia desde el inicio (m)"))
    # Equal intervals including both endpoints make sections easy to align in print.
    ax.set_xticks(np.linspace(0, length, 7))


def plate_page(items, bounds, opts, tr, guide, dataset, band, dem, step, title):
    w, h, ratio = dimensions(bounds, opts, 100, 60)
    height = max(115, 20 + len(items) * (h + 14) + 16)
    fig = new_page(177, height)
    note(fig, 2, 2, "(a) " + title, fontsize=9, weight="bold")
    axmap = axes_mm(fig, 2, 11, 54, min(height - 37, 104))
    location_map(axmap, items, guide, dataset, band, tr)
    for i, item in enumerate(items):
        top = 13 + i * (h + 14)
        ax = axes_mm(fig, 72, top, w, h)
        draw_profile(ax, item, bounds, tr)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10]))
        distance_axis(ax, bounds[1], tr)
        ax.axvline(item.path.length / 2, ls="--", lw=0.85, color=FAULT)
        note(
            fig, 62, top - 7, f"({chr(98+i)})  {item.title}", fontsize=9, weight="bold"
        )
        note(
            fig,
            172,
            top - 7,
            tr("Estación {s:g} m").format(s=item.station)
            + f" · {item.swath.azimuth_deg:.0f}°",
            fontsize=7.6,
            ha="right",
        )
        if i < len(items) - 1:
            ax.set_xlabel("")
            ax.tick_params(labelbottom=False)
    note(fig, 2, height - 12, f"{dem} · {tr('Paso máx. (m)')} {step:g}", fontsize=7)
    note(
        fig,
        174,
        height - 12,
        f"H 1:{ratio:,.0f} · EV {opts.exaggeration:g}×",
        ha="right",
        fontsize=7,
    )
    note(
        fig,
        2,
        height - 6,
        tr("Cruce con la traza")
        + " (– –) · "
        + (
            tr("Media") + " / " + tr("Mín.–máx.")
            if items[0].swath.width
            else tr("Perfil de línea central")
        ),
        fontsize=7,
    )
    return fig


def write_figures(
    filename,
    sections,
    mode,
    opts,
    tr,
    *,
    dem,
    step,
    cursor=None,
    guide=None,
    dataset=None,
    band=1,
    title="",
):
    shared = limits(sections)

    def figures():
        if mode == "plate":
            sequence = iter(sections)
            while group := list(islice(sequence, 3)):
                yield plate_page(
                    group, shared, opts, tr, guide, dataset, band, dem, step, title
                )
        else:
            groups = [sections] if mode == "overlay" else ([s] for s in sections)
            for group in groups:
                bounds = shared if opts.shared or mode == "overlay" else limits(group)
                yield profile_page(group, bounds, opts, tr, dem, step, cursor)

    with rc_context(
        {
            "font.size": 8,
            "font.family": "DejaVu Sans",
            "pdf.fonttype": 42,
            "svg.fonttype": "none",
        }
    ):
        if filename.suffix.lower() == ".pdf":
            with PdfPages(filename) as doc:
                for fig in figures():
                    doc.savefig(fig, dpi=opts.dpi)
                    fig.clear()
        elif filename.suffix.lower() != ".zip":
            # The inline PNG represents page one, using the full set of axis limits.
            fig = next(figures())
            fig.savefig(filename, dpi=opts.dpi)
            fig.clear()
        else:
            from zipfile import ZipFile, ZIP_DEFLATED
            from io import BytesIO

            with ZipFile(filename, "w", ZIP_DEFLATED) as archive:
                for i, fig in enumerate(figures(), 1):
                    buffer = BytesIO()
                    fig.savefig(buffer, format=mode.rsplit(".", 1)[-1], dpi=opts.dpi)
                    archive.writestr(
                        f"{i:03d}.{mode.rsplit('.',1)[-1]}", buffer.getvalue()
                    )
                    fig.clear()


def scarp_figure(filename, panel, title, dpi, fixed=None):
    if panel.metrics is None or panel.review is None:
        raise ValueError(
            panel.text("Choose valid fitting windows and a center before exporting.")
        )
    with rc_context(
        {"pdf.fonttype": 42, "svg.fonttype": "none", "font.family": "DejaVu Sans"}
    ):
        fig = Figure(figsize=(7.1, 5.5), layout="constrained")
        fig.get_layout_engine().set(h_pad=0.12, w_pad=0.12)
        ax = fig.subplots()
        sk.plot_scarp(
            panel.swath,
            panel.metrics,
            panel.windows["upper"],
            panel.windows["lower"],
            ax=ax,
            show_windows=True,
            text=panel.text,
        )
        heading = ax.set_title(title, loc="left", fontweight="bold", fontsize=11)
        if fixed is not None:
            from matplotlib.backends.backend_agg import FigureCanvasAgg

            # Measure the native caption, ticks and legend before fixing the physical axes.
            canvas = FigureCanvasAgg(fig)
            canvas.draw()
            # A short axis at a fixed scale must still leave room for the full legend.
            legend_h = ax.get_legend().get_window_extent(canvas.get_renderer()).height * 25.4 / fig.dpi
            bounds = (*ax.get_xlim(), *ax.get_ylim())
            w, h, _ = dimensions(bounds, fixed, fixed.width, fixed.height)
            fw, fh = fig.get_size_inches() * 25.4
            pos = ax.get_position()
            left, right = pos.x0 * fw, (1 - pos.x1) * fw
            bottom, top = pos.y0 * fh, (1 - pos.y1) * fh
            fig.set_layout_engine("none")
            # Captions can be wider than a short transect at a fixed scale.
            # Leave a full column for the legend without stretching the data axes.
            renderer = canvas.get_renderer()
            column = max([w, heading.get_window_extent(renderer).width * 25.4 / fig.dpi + 3]
                         + [t.get_bbox_patch().get_window_extent(renderer).width * 25.4 / fig.dpi + 5
                            for t in ax.texts if t.get_bbox_patch() is not None])
            label_w = ax.xaxis.label.get_window_extent(renderer).width * 25.4 / fig.dpi
            left = max(left, (label_w - w) / 2 + 3)
            column = max(column, label_w + 3)
            fw = max(165.0, left + column + right)
            ax.get_legend().set_bbox_to_anchor((column / w, 1))
            top = max(top, (ax.yaxis.label.get_window_extent(renderer).height * 25.4 / fig.dpi - h) / 2 + 3)
            bottom = max(bottom, legend_h + 5 - h)
            fh = bottom + h + top
            fig.set_size_inches(fw / 25.4, fh / 25.4)
            ax.set_position([left / fw, bottom / fh, w / fw, h / fh])
        fig.savefig(filename, dpi=dpi)
