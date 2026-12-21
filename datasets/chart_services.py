
import uuid
from io import BytesIO

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage


# ==========================================================
# PROFESSIONAL DASHBOARD THEME
# ==========================================================

COLORS = [
    "#4361EE",
    "#4895EF",
    "#4CC9F0",
    "#06D6A0",
    "#F9C74F",
    "#F8961E",
    "#F94144",
    "#9B5DE5",
    "#00B4D8",
    "#90BE6D",
]

BACKGROUND_COLOR = "#F4F7FC"
CARD_COLOR = "#FFFFFF"
TEXT_COLOR = "#25324B"
MUTED_COLOR = "#718096"
GRID_COLOR = "#E9EEF5"


def _get_chart_theme():
    return {
        "figure.facecolor": BACKGROUND_COLOR,
        "axes.facecolor": CARD_COLOR,
        "axes.edgecolor": GRID_COLOR,
        "axes.labelcolor": MUTED_COLOR,
        "axes.titlecolor": TEXT_COLOR,
        "xtick.color": MUTED_COLOR,
        "ytick.color": MUTED_COLOR,
        "text.color": TEXT_COLOR,
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 16,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.spines.bottom": False,
        "axes.grid": True,
        "grid.color": GRID_COLOR,
        "grid.linewidth": 0.8,
        "grid.alpha": 0.9,
        "legend.frameon": False,
        "figure.dpi": 120,
        "savefig.dpi": 300,
        "savefig.facecolor": BACKGROUND_COLOR,
        "savefig.bbox": "tight",
    }


# ==========================================================
# DATA VALIDATION
# ==========================================================

def _validate_columns(df, *columns):
    for column in columns:
        if column and column not in df.columns:
            raise ValueError(
                f"Column '{column}' does not exist in the dataset."
            )


def _get_numeric_series(df, column):
    _validate_columns(df, column)

    values = pd.to_numeric(df[column], errors="coerce")
    values = values.replace([np.inf, -np.inf], np.nan).dropna()

    if values.empty:
        raise ValueError(
            f"Column '{column}' does not contain valid numeric values."
        )

    return values


def _clean_label(value, max_length=25):
    if pd.isna(value):
        return "Blank"

    value = str(value)

    if len(value) > max_length:
        return value[:max_length - 3] + "..."

    return value


def _prepare_axis(ax, title, x_label=None, y_label=None):
    ax.set_title(
        title,
        loc="left",
        pad=22,
        fontsize=16,
        fontweight="bold",
        color=TEXT_COLOR,
    )

    if x_label:
        ax.set_xlabel(
            x_label,
            labelpad=12,
            fontsize=10,
            fontweight="medium",
        )

    if y_label:
        ax.set_ylabel(
            y_label,
            labelpad=12,
            fontsize=10,
            fontweight="medium",
        )

    ax.set_axisbelow(True)
    ax.grid(
        axis="y",
        linestyle="-",
        linewidth=0.8,
        alpha=0.8,
        color=GRID_COLOR,
    )
    ax.grid(axis="x", visible=False)

    ax.tick_params(
        axis="both",
        which="both",
        length=0,
        pad=8,
    )


def _format_number(value):
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"

    if abs(value) >= 1_000:
        return f"{value / 1_000:.1f}K"

    if float(value).is_integer():
        return f"{int(value):,}"

    return f"{value:,.2f}"


def _add_bar_labels(ax, containers):
    for container in containers:
        for bar in container:
            height = bar.get_height()

            if not np.isfinite(height):
                continue

            ax.annotate(
                _format_number(height),
                xy=(
                    bar.get_x() + bar.get_width() / 2,
                    height,
                ),
                xytext=(0, 5 if height >= 0 else -12),
                textcoords="offset points",
                ha="center",
                va="bottom" if height >= 0 else "top",
                fontsize=8,
                fontweight="medium",
                color=TEXT_COLOR,
            )


def _add_legend(ax, position="upper right"):
    handles, labels = ax.get_legend_handles_labels()

    if handles:
        ax.legend(
            loc=position,
            fontsize=9,
            ncol=1,
            frameon=False,
        )


def _style_x_labels(ax, labels, rotation=35):
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(
        labels,
        rotation=rotation,
        ha="right" if rotation else "center",
        fontsize=9,
    )


# ==========================================================
# DATA SELECTION
# ==========================================================

def generate_selected_data(
    df,
    x_column,
    y_column,
    aggregation,
    category_column=None,
):
    """
    Group dataset according to selected columns and aggregation.
    """

    _validate_columns(
        df,
        x_column,
        y_column,
        category_column,
    )

    if x_column == y_column:
        raise ValueError("X and Y columns cannot be the same.")

    if category_column == x_column:
        raise ValueError(
            "Category column cannot be the same as X column."
        )

    if category_column == y_column:
        raise ValueError(
            "Category column cannot be the same as Y column."
        )

    allowed_aggregations = [
        "sum",
        "mean",
        "count",
        "min",
        "max",
    ]

    if aggregation not in allowed_aggregations:
        raise ValueError("Invalid aggregation method.")

    working_df = df.copy()
    is_numeric_y = (
        pd.api.types.is_numeric_dtype(working_df[y_column])
        and not pd.api.types.is_bool_dtype(working_df[y_column])
    )
    if not is_numeric_y and aggregation != "count":
        raise ValueError(
            "Text columns support Count aggregation only. Please choose Count."
        )

    if aggregation != "count":
        working_df[y_column] = pd.to_numeric(
            working_df[y_column],
            errors="coerce",
        )

        working_df[y_column] = working_df[y_column].replace(
            [np.inf, -np.inf],
            np.nan,
        )

    group_columns = [x_column]

    if category_column:
        group_columns.append(category_column)

    try:
        if aggregation == "count":
            result = (
                working_df
                .groupby(
                    group_columns,
                    dropna=False,
                    sort=False,
                )[y_column]
                .count()
                .reset_index(name=y_column)
            )

        else:
            result = (
                working_df
                .groupby(
                    group_columns,
                    dropna=False,
                    sort=False,
                )[y_column]
                .agg(aggregation)
                .reset_index()
            )

    except (TypeError, ValueError) as error:
        raise ValueError(
            f"Could not apply '{aggregation}' aggregation: {error}"
        )

    if result.empty:
        raise ValueError(
            "No data available after applying the selected aggregation."
        )

    result[y_column] = pd.to_numeric(
        result[y_column],
        errors="coerce",
    )

    result = result.dropna(subset=[y_column])

    if result.empty:
        raise ValueError(
            "No valid numeric data available for this chart."
        )

    return result


def get_selection_preview(df, limit=100):
    """
    Return selected dataset preview in JSON-compatible format.
    """

    preview_df = df.head(limit).copy()

    return {
        "columns": list(preview_df.columns),
        "records": preview_df.to_json(
            orient="records",
            date_format="iso",
        ),
        "total_rows": len(df),
    }


# ==========================================================
# BAR CHART
# ==========================================================

def _draw_bar_chart(ax, data, x_column, y_column, category_column):
    labels = [
        _clean_label(value)
        for value in data[x_column].tolist()
    ]

    if category_column:
        pivot = data.pivot_table(
            index=x_column,
            columns=category_column,
            values=y_column,
            aggfunc="sum",
            fill_value=0,
            sort=False,
        )

        pivot = pivot.head(30)

        x = np.arange(len(pivot))
        category_count = max(len(pivot.columns), 1)

        width = min(0.8 / category_count, 0.25)

        containers = []

        for index, category in enumerate(pivot.columns):
            offset = (
                index - (category_count - 1) / 2
            ) * width

            bars = ax.bar(
                x + offset,
                pivot[category].values,
                width=width * 0.9,
                color=COLORS[index % len(COLORS)],
                label=_clean_label(category),
                edgecolor="white",
                linewidth=0.7,
            )

            containers.append(bars)

        _style_x_labels(
            ax,
            [_clean_label(value) for value in pivot.index],
        )

        _add_legend(ax)

        if len(pivot) <= 15 and category_count <= 5:
            _add_bar_labels(ax, containers)

    else:
        data = data.head(30)

        bars = ax.bar(
            range(len(data)),
            data[y_column].values,
            width=0.65,
            color=COLORS[0],
            edgecolor="white",
            linewidth=0.8,
            zorder=3,
        )

        _style_x_labels(
            ax,
            [
                _clean_label(value)
                for value in data[x_column]
            ],
        )

        if len(data) <= 25:
            _add_bar_labels(ax, [bars])

    return ax


# ==========================================================
# LINE CHART
# ==========================================================

def _draw_line_chart(ax, data, x_column, y_column, category_column):
    if category_column:
        pivot = data.pivot_table(
            index=x_column,
            columns=category_column,
            values=y_column,
            aggfunc="sum",
            sort=False,
        ).head(100)

        for index, category in enumerate(pivot.columns):
            ax.plot(
                range(len(pivot)),
                pivot[category].values,
                marker="o",
                markersize=5,
                linewidth=2.5,
                color=COLORS[index % len(COLORS)],
                label=_clean_label(category),
            )

        _style_x_labels(
            ax,
            [_clean_label(value) for value in pivot.index],
        )

        _add_legend(ax)

    else:
        data = data.head(100)

        ax.plot(
            range(len(data)),
            data[y_column].values,
            color=COLORS[0],
            linewidth=2.8,
            marker="o",
            markersize=5,
            markerfacecolor="white",
            markeredgewidth=2,
            markeredgecolor=COLORS[0],
        )

        ax.fill_between(
            range(len(data)),
            data[y_column].values,
            alpha=0.10,
            color=COLORS[0],
        )

        _style_x_labels(
            ax,
            [_clean_label(value) for value in data[x_column]],
        )

    return ax


# ==========================================================
# PIE CHART
# ==========================================================

def _draw_pie_chart(ax, df, x_column, y_column):
    pie_data = (
        df.groupby(
            x_column,
            dropna=False,
            sort=False,
        )[y_column]
        .sum()
        .sort_values(ascending=False)
    )

    pie_data = pie_data.head(10)

    if pie_data.empty:
        raise ValueError("No data available for the pie chart.")

    if (pie_data < 0).any():
        raise ValueError(
            "Pie charts cannot display negative values."
        )

    if pie_data.sum() <= 0:
        raise ValueError(
            "Pie chart requires a positive total value."
        )

    labels = [
        _clean_label(value)
        for value in pie_data.index
    ]

    wedges, _, autotexts = ax.pie(
        pie_data.values,
        labels=None,
        autopct=lambda pct: f"{pct:.1f}%" if pct >= 3 else "",
        startangle=90,
        counterclock=False,
        colors=COLORS[:len(pie_data)],
        pctdistance=0.72,
        wedgeprops={
            "width": 0.48,
            "edgecolor": "white",
            "linewidth": 2,
        },
        textprops={
            "color": "white",
            "fontsize": 9,
            "fontweight": "bold",
        },
    )

    for text in autotexts:
        text.set_color(TEXT_COLOR)

    ax.legend(
        wedges,
        labels,
        title=x_column,
        loc="center left",
        bbox_to_anchor=(1.0, 0.5),
        fontsize=9,
        frameon=False,
    )

    ax.set_aspect("equal")

    return ax


# ==========================================================
# SCATTER CHART
# ==========================================================

def _draw_scatter_chart(ax, df, x_column, y_column, category_column):
    _validate_columns(df, x_column, y_column)

    scatter_df = df.copy()

    scatter_df[x_column] = pd.to_numeric(
        scatter_df[x_column],
        errors="coerce",
    )

    scatter_df[y_column] = pd.to_numeric(
        scatter_df[y_column],
        errors="coerce",
    )

    scatter_df = scatter_df.replace(
        [np.inf, -np.inf],
        np.nan,
    ).dropna(subset=[x_column, y_column])

    if scatter_df.empty:
        raise ValueError(
            "Scatter chart requires numeric X and Y columns."
        )

    if len(scatter_df) > 5000:
        scatter_df = scatter_df.sample(
            n=5000,
            random_state=42,
        )

    if category_column:
        categories = (
            scatter_df[category_column]
            .fillna("Blank")
            .unique()
        )

        for index, category in enumerate(categories[:10]):
            subset = scatter_df[
                scatter_df[category_column].fillna("Blank") == category
            ]

            ax.scatter(
                subset[x_column],
                subset[y_column],
                s=55,
                alpha=0.72,
                color=COLORS[index % len(COLORS)],
                edgecolors="white",
                linewidths=0.6,
                label=_clean_label(category),
            )

        _add_legend(ax)

    else:
        ax.scatter(
            scatter_df[x_column],
            scatter_df[y_column],
            s=60,
            alpha=0.72,
            color=COLORS[0],
            edgecolors="white",
            linewidths=0.7,
        )

    return ax


# ==========================================================
# HISTOGRAM
# ==========================================================

def _draw_histogram(ax, df, y_column):
    values = _get_numeric_series(df, y_column)

    ax.hist(
        values,
        bins="auto",
        color=COLORS[0],
        edgecolor="white",
        linewidth=1.2,
        alpha=0.9,
    )

    ax.set_ylabel("Frequency")
    ax.set_xlabel(y_column)

    return ax


# ==========================================================
# AREA CHART
# ==========================================================

def _draw_area_chart(ax, data, x_column, y_column, category_column):
    if category_column:
        pivot = data.pivot_table(
            index=x_column,
            columns=category_column,
            values=y_column,
            aggfunc="sum",
            fill_value=0,
            sort=False,
        ).head(100)

        x = np.arange(len(pivot))

        for index, category in enumerate(pivot.columns):
            ax.fill_between(
                x,
                pivot[category].values,
                alpha=0.35,
                color=COLORS[index % len(COLORS)],
                label=_clean_label(category),
            )

            ax.plot(
                x,
                pivot[category].values,
                linewidth=1.8,
                color=COLORS[index % len(COLORS)],
            )

        _style_x_labels(
            ax,
            [_clean_label(value) for value in pivot.index],
        )

        _add_legend(ax)

    else:
        data = data.head(100)

        x = np.arange(len(data))
        y = data[y_column].values

        ax.fill_between(
            x,
            y,
            color=COLORS[0],
            alpha=0.25,
        )

        ax.plot(
            x,
            y,
            color=COLORS[0],
            linewidth=2.5,
        )

        _style_x_labels(
            ax,
            [_clean_label(value) for value in data[x_column]],
        )

    return ax


# ==========================================================
# BOX PLOT
# ==========================================================

def _draw_box_chart(ax, df, x_column, y_column, category_column):
    values = pd.to_numeric(
        df[y_column],
        errors="coerce",
    )

    working_df = df.copy()
    working_df["_chart_value"] = values

    working_df = working_df.replace(
        [np.inf, -np.inf],
        np.nan,
    ).dropna(subset=["_chart_value"])

    if category_column:
        grouped_data = []
        labels = []

        for category, group in working_df.groupby(
            category_column,
            dropna=False,
            sort=False,
        ):
            group_values = group["_chart_value"].dropna()

            if not group_values.empty:
                grouped_data.append(group_values.values)
                labels.append(_clean_label(category))

        if not grouped_data:
            raise ValueError("No valid data available for the box chart.")

        ax.boxplot(
            grouped_data,
            labels=labels,
            patch_artist=True,
            showfliers=False,
            medianprops={
                "color": "#F8961E",
                "linewidth": 2,
            },
            boxprops={
                "facecolor": "#DCE7FF",
                "edgecolor": COLORS[0],
                "linewidth": 1.5,
            },
            whiskerprops={
                "color": COLORS[0],
                "linewidth": 1.4,
            },
            capprops={
                "color": COLORS[0],
                "linewidth": 1.4,
            },
        )

        ax.tick_params(axis="x", rotation=30)

    else:
        if working_df.empty:
            raise ValueError("No valid data available for the box chart.")

        ax.boxplot(
            working_df["_chart_value"].values,
            patch_artist=True,
            showfliers=True,
            medianprops={
                "color": "#F8961E",
                "linewidth": 2,
            },
            boxprops={
                "facecolor": "#DCE7FF",
                "edgecolor": COLORS[0],
                "linewidth": 1.5,
            },
            whiskerprops={
                "color": COLORS[0],
                "linewidth": 1.4,
            },
            capprops={
                "color": COLORS[0],
                "linewidth": 1.4,
            },
            flierprops={
                "marker": "o",
                "markersize": 4,
                "markerfacecolor": COLORS[1],
                "markeredgecolor": "white",
            },
        )

        ax.set_xticks([1])
        ax.set_xticklabels([y_column])

    ax.set_ylabel(y_column)

    return ax


# ==========================================================
# HEATMAP
# ==========================================================

def _draw_heatmap(ax, df):
    numeric_df = df.select_dtypes(include=[np.number])

    numeric_df = numeric_df.replace(
        [np.inf, -np.inf],
        np.nan,
    )

    if numeric_df.shape[1] < 2:
        raise ValueError(
            "Heatmap requires at least two numeric columns."
        )

    correlation = numeric_df.corr()

    if correlation.empty:
        raise ValueError(
            "Unable to calculate correlation for this dataset."
        )

    values = correlation.values

    image = ax.imshow(
        values,
        cmap="Blues",
        vmin=-1,
        vmax=1,
        aspect="auto",
    )

    labels = [
        _clean_label(column, 18)
        for column in correlation.columns
    ]

    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))

    ax.set_xticklabels(
        labels,
        rotation=40,
        ha="right",
        fontsize=9,
    )

    ax.set_yticklabels(
        labels,
        fontsize=9,
    )

    for row in range(values.shape[0]):
        for column in range(values.shape[1]):
            value = values[row, column]

            if np.isfinite(value):
                ax.text(
                    column,
                    row,
                    f"{value:.2f}",
                    ha="center",
                    va="center",
                    fontsize=9,
                    color=(
                        "white"
                        if abs(value) > 0.55
                        else TEXT_COLOR
                    ),
                    fontweight="medium",
                )

    colorbar = ax.figure.colorbar(
        image,
        ax=ax,
        fraction=0.046,
        pad=0.04,
    )

    colorbar.set_label(
        "Correlation",
        fontsize=9,
    )

    colorbar.outline.set_visible(False)

    ax.grid(False)

    return ax


# ==========================================================
# MAIN CHART GENERATOR
# ==========================================================

def generate_chart(
    df,
    result,
    x_column,
    y_column,
    chart_type,
    chart_title="",
    category_column=None,
    aggregation="sum",
):
    """
    Generate a professional dashboard-style chart.

    Returns:
        URL of the generated chart image.
    """

    allowed_chart_types = [
        "bar",
        "line",
        "pie",
        "scatter",
        "histogram",
        "area",
        "box",
        "heatmap",
    ]

    if chart_type not in allowed_chart_types:
        raise ValueError("Unsupported chart type.")

    if df is None or df.empty:
        raise ValueError("Dataset is empty.")

    _validate_columns(
        df,
        x_column,
        y_column,
        category_column,
    )

    if category_column == x_column:
        raise ValueError(
            "Category column cannot be the same as X column."
        )

    if category_column == y_column:
        raise ValueError(
            "Category column cannot be the same as Y column."
        )

    title = (
        chart_title.strip()
        if chart_title and chart_title.strip()
        else f"{chart_type.title()} Chart"
    )

    is_numeric_y = (
        pd.api.types.is_numeric_dtype(df[y_column])
        and not pd.api.types.is_bool_dtype(df[y_column])
    )
    if not is_numeric_y and aggregation != "count":
        raise ValueError(
            "Text columns support Count aggregation only. Please choose Count."
        )
    if chart_type in ["scatter", "histogram", "box"] and not is_numeric_y:
        raise ValueError(
            f"{chart_type.title()} charts require a numeric Y-axis column. "
            "Choose Bar, Line, Pie or Area for text columns with Count."
        )

    fig = None

    try:
        with plt.rc_context(_get_chart_theme()):

            fig, ax = plt.subplots(
                figsize=(12, 7),
            )

            fig.patch.set_facecolor(BACKGROUND_COLOR)
            ax.set_facecolor(CARD_COLOR)

            # --------------------------------------------------
            # PREPARE AGGREGATED DATA
            # --------------------------------------------------

            if chart_type not in ["scatter", "histogram", "box", "heatmap"]:
                chart_data = generate_selected_data(
                    df=df,
                    x_column=x_column,
                    y_column=y_column,
                    aggregation=aggregation,
                    category_column=category_column,
                )
            else:
                chart_data = df.copy()

            # --------------------------------------------------
            # CHART TYPE ROUTING
            # --------------------------------------------------

            if chart_type == "bar":

                _draw_bar_chart(
                    ax,
                    chart_data,
                    x_column,
                    y_column,
                    category_column,
                )

                _prepare_axis(
                    ax,
                    title,
                    x_column,
                    y_column,
                )

            elif chart_type == "line":

                _draw_line_chart(
                    ax,
                    chart_data,
                    x_column,
                    y_column,
                    category_column,
                )

                _prepare_axis(
                    ax,
                    title,
                    x_column,
                    y_column,
                )

            elif chart_type == "pie":

                _draw_pie_chart(
                    ax,
                    chart_data,
                    x_column,
                    y_column,
                )

                ax.set_title(
                    title,
                    loc="left",
                    pad=20,
                    fontsize=16,
                    fontweight="bold",
                )

            elif chart_type == "scatter":

                _draw_scatter_chart(
                    ax,
                    df,
                    x_column,
                    y_column,
                    category_column,
                )

                _prepare_axis(
                    ax,
                    title,
                    x_column,
                    y_column,
                )

            elif chart_type == "histogram":

                _draw_histogram(
                    ax,
                    df,
                    y_column,
                )

                _prepare_axis(
                    ax,
                    title,
                    x_label=y_column,
                    y_label="Frequency",
                )

            elif chart_type == "area":

                _draw_area_chart(
                    ax,
                    chart_data,
                    x_column,
                    y_column,
                    category_column,
                )

                _prepare_axis(
                    ax,
                    title,
                    x_column,
                    y_column,
                )

            elif chart_type == "box":

                _draw_box_chart(
                    ax,
                    df,
                    x_column,
                    y_column,
                    category_column,
                )

                _prepare_axis(
                    ax,
                    title,
                    x_label=category_column or y_column,
                    y_label=y_column,
                )

            elif chart_type == "heatmap":

                _draw_heatmap(
                    ax,
                    df,
                )

                ax.set_title(
                    title,
                    loc="left",
                    pad=20,
                    fontsize=16,
                    fontweight="bold",
                )

            # --------------------------------------------------
            # NUMBER FORMATTING
            # --------------------------------------------------

            if chart_type not in ["pie", "heatmap", "box"]:
                ax.yaxis.set_major_formatter(
                    mticker.FuncFormatter(
                        lambda value, position: _format_number(value)
                    )
                )

            # --------------------------------------------------
            # FOOTER / LAYOUT
            # --------------------------------------------------

            fig.text(
                0.99,
                0.015,
                "Generated by Excel to Diagram",
                ha="right",
                fontsize=8,
                color=MUTED_COLOR,
            )

            fig.tight_layout(
                rect=[0.02, 0.04, 0.98, 0.96],
                pad=2.5,
            )

            # --------------------------------------------------
            # SAVE HIGH-RESOLUTION IMAGE
            # --------------------------------------------------

            image_buffer = BytesIO()

            fig.savefig(
                image_buffer,
                format="png",
                dpi=300,
                bbox_inches="tight",
                facecolor=BACKGROUND_COLOR,
                edgecolor="none",
                pad_inches=0.25,
            )

            image_buffer.seek(0)

            file_name = f"charts/{uuid.uuid4().hex}.png"

            saved_path = default_storage.save(
                file_name,
                ContentFile(image_buffer.getvalue()),
            )

            image_buffer.close()

            return default_storage.url(saved_path)

    except ValueError:
        raise

    except Exception as error:
        raise ValueError(
            f"Could not generate chart: {error}"
        )

    finally:
        if fig is not None:
            plt.close(fig)
