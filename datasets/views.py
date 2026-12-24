import json
import logging
from io import BytesIO
from xml.sax.saxutils import escape

import pandas as pd

from django.http import FileResponse, Http404
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages

from .models import Dataset
from .forms import DatasetUploadForm, ColumnSelectionForm
from .services import read_dataset, get_dataset_preview
from .merge_services import build_merged_dataset
from .chart_services import generate_selected_data, get_selection_preview, generate_chart

logger = logging.getLogger(__name__)
MAX_TEMP_CHART_PAYLOAD = 15 * 1024 * 1024
MAX_CHART_ROWS = 100_000
MAX_CHART_COLUMNS = 100


def _column_choices(df):
    columns = [str(column) for column in df.columns]
    numeric_columns = [
        str(column) for column in df.columns
        if pd.api.types.is_numeric_dtype(df[column])
        and not pd.api.types.is_bool_dtype(df[column])
    ]
    return columns, numeric_columns



def _generate_automatic_charts(df):
    """
    Select a balanced set of useful charts from the cleaned dataset.

    Prefer low-cardinality business dimensions for comparisons, detect likely
    date columns for trends, and avoid treating identifier-like columns as
    meaningful categories. All decisions are deterministic and local.
    """
    if df is None or df.empty:
        return []

    numeric = [
        str(column) for column in df.columns
        if pd.api.types.is_numeric_dtype(df[column])
        and not pd.api.types.is_bool_dtype(df[column])
    ]

    date_columns = []
    categorical = []
    for column in df.columns:
        name = str(column)
        series = df[column]
        if name in numeric or pd.api.types.is_bool_dtype(series):
            continue

        lowered = name.lower()
        date_name = any(token in lowered for token in (
            "date", "time", "month", "year", "period"
        ))
        parsed = pd.to_datetime(series, errors="coerce")
        parse_ratio = float(parsed.notna().mean()) if len(series) else 0.0
        if date_name and parse_ratio >= 0.65:
            date_columns.append(name)
            continue

        unique_count = int(series.nunique(dropna=True))
        unique_ratio = unique_count / max(len(series), 1)
        identifier_name = any(token in lowered for token in (
            "id", "code", "uuid", "email", "phone", "serial"
        ))
        if (
            not identifier_name
            and 2 <= unique_count <= 20
            and unique_ratio <= 0.35
        ):
            categorical.append(name)

    charts = []

    def add_chart(title, chart_type, x_column, y_column, build):
        try:
            url = build()
            charts.append({
                "title": title,
                "type": chart_type,
                "url": url,
                "x_column": x_column,
                "y_column": y_column,
            })
        except (ValueError, TypeError, KeyError) as error:
            logger.info("Automatic %s chart skipped (%s / %s): %s",
                        chart_type, x_column, y_column, error)

    # Date trends: sort chronologically before grouping so line charts follow time.
    if date_columns and numeric:
        date_column = date_columns[0]
        working = df.copy()
        working[date_column] = pd.to_datetime(
            working[date_column], errors="coerce"
        )
        working = working.dropna(subset=[date_column]).sort_values(date_column)
        if not working.empty:
            for measure in numeric[:2]:
                add_chart(
                    f"{measure} over time",
                    "Line chart",
                    date_column,
                    measure,
                    lambda working=working, date_column=date_column, measure=measure: generate_chart(
                        df=working,
                        result=generate_selected_data(
                            df=working, x_column=date_column,
                            y_column=measure, aggregation="sum"
                        ),
                        x_column=date_column, y_column=measure,
                        chart_type="line",
                        chart_title=f"{measure} over time",
                        aggregation="sum",
                    ),
                )

    # Compare numeric measures across meaningful business categories.
    for dimension in categorical[:2]:
        for measure in numeric[:2]:
            add_chart(
                f"Average {measure} by {dimension}",
                "Bar chart",
                dimension,
                measure,
                lambda dimension=dimension, measure=measure: generate_chart(
                    df=df,
                    result=generate_selected_data(
                        df=df, x_column=dimension, y_column=measure,
                        aggregation="mean"
                    ),
                    x_column=dimension, y_column=measure,
                    chart_type="bar",
                    chart_title=f"Average {measure} by {dimension}",
                    aggregation="mean",
                ),
            )

    # Show the distribution of a small number of numeric measures.
    for column in numeric[:3]:
        add_chart(
            f"{column} distribution",
            "Histogram",
            column,
            column,
            lambda column=column: generate_chart(
                df=df, result=df[[column]],
                x_column=column, y_column=column,
                chart_type="histogram",
                chart_title=f"{column} distribution",
            ),
        )

    # Reveal relationships between numeric measures when at least two exist.
    if len(numeric) >= 2:
        x_column, y_column = numeric[:2]
        add_chart(
            f"{y_column} vs {x_column}",
            "Scatter plot",
            x_column,
            y_column,
            lambda: generate_chart(
                df=df, result=df,
                x_column=x_column, y_column=y_column,
                chart_type="scatter",
                chart_title=f"{y_column} vs {x_column}",
            ),
        )

    # Correlation is useful with several measures; avoid redundant tiny heatmaps.
    if len(numeric) >= 3:
        first_numeric = numeric[:12]
        numeric_df = df[first_numeric]
        add_chart(
            "Numeric data correlation",
            "Heatmap",
            first_numeric[0],
            first_numeric[1],
            lambda: generate_chart(
                df=numeric_df, result=numeric_df,
                x_column=first_numeric[0], y_column=first_numeric[1],
                chart_type="heatmap",
                chart_title="Numeric Data Correlation",
            ),
        )

    # Keep the dashboard concise and avoid showing many near-identical charts.
    return charts[:10]


def _build_data_insights(df):
    """Generate explainable insights locally without sending data to an AI provider."""
    insights = []
    numeric = [col for col in df.columns if pd.api.types.is_numeric_dtype(df[col]) and not pd.api.types.is_bool_dtype(df[col])]
    categorical = [col for col in df.columns if col not in numeric and df[col].nunique(dropna=True) > 1]
    for column in numeric[:4]:
        values = pd.to_numeric(df[column], errors="coerce").dropna()
        if not values.empty:
            insights.append({
                "title": f"{column}: numeric summary",
                "detail": f"Average {values.mean():,.2f}; median {values.median():,.2f}; range {values.min():,.2f} to {values.max():,.2f}.",
            })
    for column in categorical[:4]:
        counts = df[column].astype("string").value_counts(dropna=True)
        if not counts.empty:
            label = str(counts.index[0])
            share = counts.iloc[0] / max(len(df), 1) * 100
            insights.append({
                "title": f"{column}: most common value",
                "detail": f"{label} appears {int(counts.iloc[0]):,} times ({share:.1f}% of records).",
            })
    return insights[:8] or [{
        "title": "Dataset overview",
        "detail": "The dataset is ready for review. More patterns may appear when columns contain useful variation.",
    }]


def download_insights_pdf(request):
    if request.method != "POST":
        raise Http404("Submit the temporary cleaned dataset to export a report.")
    raw_payload = request.POST.get("cleaned_data_json") or request.session.get("vizora_cleaned_data", "")
    if not raw_payload or len(raw_payload.encode("utf-8")) > MAX_TEMP_CHART_PAYLOAD:
        raise Http404("The temporary cleaned dataset is unavailable. Please upload and clean your files again.")
    try:
        records = json.loads(raw_payload)
        if not isinstance(records, list) or not records or len(records) > MAX_CHART_ROWS:
            raise ValueError("Invalid cleaned dataset.")
        df = pd.DataFrame.from_records(records)
        if df.empty or df.shape[1] > MAX_CHART_COLUMNS:
            raise ValueError("The cleaned dataset is empty or has too many columns.")
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        output = BytesIO()
        document = SimpleDocTemplate(output, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=18*mm, bottomMargin=18*mm, title="Vizora Data Insights Report")
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(name="VizoraSmall", parent=styles["BodyText"], fontSize=8, leading=11, textColor=colors.HexColor("#475569")))
        story = [Paragraph("Vizora Data Insights Report", styles["Title"]), Paragraph("Generated locally from your temporary cleaned dataset.", styles["VizoraSmall"]), Spacer(1, 8*mm)]
        summary = [["Metric", "Value"], ["Total records", f"{len(df):,}"], ["Total columns", f"{len(df.columns):,}"], ["Numeric columns", f"{sum(pd.api.types.is_numeric_dtype(df[x]) and not pd.api.types.is_bool_dtype(df[x]) for x in df.columns):,}"]]
        table = Table(summary, colWidths=[75*mm, 75*mm])
        table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#172b55")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.4,colors.HexColor("#dbe3ef")),("PADDING",(0,0),(-1,-1),7)]))
        story.extend([Paragraph("Dataset summary", styles["Heading2"]), table, Spacer(1, 6*mm), Paragraph("Automated insights", styles["Heading2"])])
        for item in _build_data_insights(df):
            story.extend([Paragraph(f"<b>{escape(item['title'])}</b><br/>{escape(item['detail'])}", styles["BodyText"]), Spacer(1, 3*mm)])
        story.append(Paragraph("Column profile", styles["Heading2"]))
        profile = [["Column", "Data type", "Unique", "Missing"]]
        for column in df.columns[:40]:
            profile.append([Paragraph(escape(str(column)), styles["VizoraSmall"]), str(df[column].dtype), f"{df[column].nunique(dropna=True):,}", f"{int(df[column].isna().sum()):,}"])
        profile_table = Table(profile, repeatRows=1, colWidths=[65*mm, 35*mm, 30*mm, 25*mm])
        profile_table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#172b55")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.35,colors.HexColor("#dbe3ef")),("PADDING",(0,0),(-1,-1),5),("FONTSIZE",(0,0),(-1,-1),8)]))
        story.append(profile_table)
        document.build(story)
        output.seek(0)
        return FileResponse(output, as_attachment=True, filename="vizora-data-insights-report.pdf", content_type="application/pdf")
    except Exception as error:
        logger.exception("Unable to create temporary PDF insights report")
        raise Http404("The PDF report could not be created.") from error


def home(request):
    context = {
        "form": DatasetUploadForm(),
        "column_form": None,
        "dataset": None,
        "preview": None,
        "selection_preview": None,
        "selection_result": None,
        "chart_url": None,
        "merge_result": None,
        "merge_preview": None,
        "cleaned_data_json": None,
        "auto_charts": [],
    }
    dataset = None
    latest_dataset = Dataset.objects.order_by("-created_at").first()

    if request.method == "POST" and request.POST.get("action") == "merge_clean":
        try:
            merged_df, stats = build_merged_dataset(
                request.FILES.getlist("files"),
                duplicate_columns=request.POST.get("duplicate_columns", "").strip(),
            )
            preview = get_dataset_preview(merged_df)
            records = preview["records"]
            if isinstance(records, str):
                records = json.loads(records)
            context["merge_result"] = stats
            numeric_columns = [
                str(column) for column in merged_df.columns
                if pd.api.types.is_numeric_dtype(merged_df[column])
                and not pd.api.types.is_bool_dtype(merged_df[column])
            ]
            categorical_columns = [
                str(column) for column in merged_df.columns
                if str(column) not in numeric_columns
            ]
            context["dashboard_insights"] = {
                "total_records": len(merged_df),
                "total_columns": len(merged_df.columns),
                "numeric_columns": len(numeric_columns),
                "categorical_columns": len(categorical_columns),
                "unique_values": int(sum(merged_df[column].nunique(dropna=True) for column in merged_df.columns)),
                "quality_score": stats["data_quality_score"],
                "quality_label": (
                    "Excellent" if stats["data_quality_score"] >= 90
                    else "Good" if stats["data_quality_score"] >= 75
                    else "Needs review"
                ),
                "rows_removed": stats["rows_before"] - stats["rows_after"],
            }
            context["ai_insights"] = _build_data_insights(merged_df)
            context["auto_charts"] = _generate_automatic_charts(merged_df)
            context["merge_preview"] = {
                "columns": preview["columns"],
                "records": records,
                "total_rows": preview["total_rows"],
                "total_columns": preview["total_columns"],
            }
            context["cleaned_data_json"] = merged_df.to_json(
                orient="records", date_format="iso"
            )
            columns, numeric_columns = _column_choices(merged_df)
            context["column_form"] = ColumnSelectionForm(
                columns=columns, numeric_columns=numeric_columns,
                initial={"dataset_id": ""},
            )
            messages.success(
                request,
                "Automatic cleaning completed. Review the cleaned preview before opening Chart Builder.",
            )
        except ValueError as error:
            messages.error(request, str(error))
        except Exception:
            logger.exception("Multi-file merge and cleaning failed")
            messages.error(request, "Unable to merge these files. Please check their formats and try again.")

    if request.method == "POST" and request.POST.get("action") == "upload":
        form = DatasetUploadForm(request.POST, request.FILES)
        context["form"] = form
        if form.is_valid():
            uploaded_file = form.cleaned_data["file"]
            try:
                df = read_dataset(uploaded_file)
                uploaded_file.seek(0)
                Dataset.objects.create(
                    file=uploaded_file,
                    original_name=uploaded_file.name,
                    file_type=uploaded_file.name.rsplit(".", 1)[-1].lower(),
                    row_count=len(df),
                    column_count=len(df.columns),
                )
                messages.success(request, "Dataset uploaded successfully!")
                return render(request, "datasets/home.html", context)
            except Exception:
                logger.exception("Dataset upload failed")
                messages.error(request, "Unable to process the uploaded file.")

    if request.method == "POST" and request.POST.get("action") == "select_columns":
        source = request.POST.get("data_source", "uploaded")
        try:
            if source == "cleaned":
                raw_payload = request.POST.get("cleaned_data_json", "")
                if not raw_payload or len(raw_payload.encode("utf-8")) > MAX_TEMP_CHART_PAYLOAD:
                    raise ValueError("Your temporary cleaned dataset is missing or too large. Please run Merge & Clean again.")
                records = json.loads(raw_payload)
                if not isinstance(records, list) or not records or len(records) > MAX_CHART_ROWS:
                    raise ValueError("The temporary dataset must contain between 1 and 100,000 rows.")
                if not all(isinstance(row, dict) for row in records):
                    raise ValueError("The temporary dataset format is invalid.")
                df = pd.DataFrame.from_records(records)
                if df.shape[1] > MAX_CHART_COLUMNS:
                    raise ValueError(f"The temporary dataset cannot exceed {MAX_CHART_COLUMNS} columns.")
                dataset = None
            else:
                dataset = get_object_or_404(Dataset, pk=request.POST.get("dataset_id"))
                with dataset.file.open("rb") as file:
                    df = read_dataset(file)

            columns, numeric_columns = _column_choices(df)
            column_form = ColumnSelectionForm(
                request.POST, columns=columns, numeric_columns=numeric_columns,
            )
            context["column_form"] = column_form

            if column_form.is_valid():
                x_column = column_form.cleaned_data["x_column"]
                y_column = column_form.cleaned_data["y_column"]
                category_column = column_form.cleaned_data["category_column"] or None
                aggregation = column_form.cleaned_data["aggregation"]
                chart_type = column_form.cleaned_data["chart_type"]
                chart_title = column_form.cleaned_data["chart_title"]
                result = generate_selected_data(
                    df=df, x_column=x_column, y_column=y_column,
                    aggregation=aggregation, category_column=category_column,
                )
                selection_preview = get_selection_preview(result)
                context["selection_preview"] = {
                    "columns": selection_preview["columns"],
                    "records": json.loads(selection_preview["records"]),
                    "total_rows": selection_preview["total_rows"],
                }
                context["chart_url"] = generate_chart(
                    df=df, result=result, x_column=x_column, y_column=y_column,
                    chart_type=chart_type, chart_title=chart_title,
                    category_column=category_column, aggregation=aggregation,
                )
                context["selection_result"] = {
                    "x_column": x_column, "y_column": y_column,
                    "category_column": category_column, "aggregation": aggregation,
                    "chart_type": chart_type, "chart_title": chart_title,
                }
                if source == "cleaned":
                    context["cleaned_data_json"] = raw_payload
                    context["cleaned_source_selected"] = True
                    head = df.head(100)
                    context["merge_preview"] = {
                        "columns": columns,
                        "records": head.astype(object).where(pd.notna(head), None).to_dict(orient="records"),
                        "total_rows": len(df), "total_columns": len(columns),
                    }
                    context["merge_result"] = {
                        "files_merged": "Temporary session dataset",
                        "rows_before": len(df), "rows_after": len(df),
                        "missing_rows_removed": 0, "duplicates_removed": 0,
                        "missing_before": 0, "missing_filled": 0, "missing_after": 0,
                        "empty_columns_removed": 0,
                        "file_names": ["Browser session data"],
                        "duplicate_columns": [],
                    }
                messages.success(request, "Data processed and chart generated successfully!")
            else:
                messages.error(request, "Please correct the chart configuration.")
        except ValueError as error:
            logger.warning("Chart generation validation failed: %s", error)
            messages.error(request, str(error))
        except Exception:
            logger.exception("Chart generation failed")
            messages.error(request, "Unable to generate the chart. Please check the server logs.")

    if dataset is None and request.method == "GET":
        dataset = latest_dataset

    if dataset:
        context["dataset"] = dataset
        try:
            with dataset.file.open("rb") as file:
                df = read_dataset(file)
            preview = get_dataset_preview(df)
            records = preview["records"]
            if isinstance(records, str):
                records = json.loads(records)
            context["preview"] = {
                "columns": preview["columns"], "records": records,
                "total_rows": preview["total_rows"],
                "total_columns": preview["total_columns"],
                "data_types": preview["data_types"],
            }
            columns, numeric_columns = _column_choices(df)
            if context["column_form"] is None:
                context["column_form"] = ColumnSelectionForm(
                    columns=columns, numeric_columns=numeric_columns,
                    initial={"dataset_id": dataset.id},
                )
        except Exception:
            logger.exception("Unable to load dataset")
            messages.error(request, "Unable to load the selected dataset.")

    if context["column_form"] is None:
        context["column_form"] = ColumnSelectionForm(
            columns=[], numeric_columns=[], initial={"dataset_id": ""},
        )

    return render(request, "datasets/home.html", context)


def download_merged(request):
    if request.method != "POST":
        raise Http404("Submit the temporary cleaned dataset to download it.")
    raw_payload = request.POST.get("cleaned_data_json") or request.session.get("vizora_cleaned_data", "")
    if not raw_payload or len(raw_payload.encode("utf-8")) > MAX_TEMP_CHART_PAYLOAD:
        raise Http404("The temporary cleaned dataset is unavailable. Please upload and clean your files again.")
    try:
        records = json.loads(raw_payload)
        if not isinstance(records, list) or len(records) > MAX_CHART_ROWS:
            raise ValueError("Invalid cleaned dataset.")
        df = pd.DataFrame.from_records(records)
        if df.empty or df.shape[1] > MAX_CHART_COLUMNS:
            raise ValueError("The cleaned dataset is empty or has too many columns.")
        output = BytesIO()
        df.to_excel(output, index=False, engine="openpyxl")
        output.seek(0)
    except Exception as error:
        logger.exception("Unable to create in-memory cleaned export")
        raise Http404("The cleaned Excel file could not be created.") from error
    return FileResponse(
        output, as_attachment=True, filename="vizora-cleaned-merged-data.xlsx",
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


WORKSPACE_PAGES = {
    "dashboard": "Dashboard",
    "upload": "Upload Project Files",
    "cleaning": "Cleaning Report",
    "insights": "Data Insights",
    "charts": "Charts",
    "export": "Export",
}


def _get_workspace_dataframe(request):
    """Load the short-lived cleaned dataset from the user's Django session."""
    raw_payload = request.session.get("vizora_cleaned_data")
    if not raw_payload:
        return None, None
    if len(raw_payload.encode("utf-8")) > MAX_TEMP_CHART_PAYLOAD:
        request.session.pop("vizora_cleaned_data", None)
        request.session.pop("vizora_merge_stats", None)
        return None, None
    try:
        records = json.loads(raw_payload)
        if not isinstance(records, list) or not records or len(records) > MAX_CHART_ROWS:
            raise ValueError("Invalid temporary dataset.")
        df = pd.DataFrame.from_records(records)
        if df.empty or df.shape[1] > MAX_CHART_COLUMNS:
            raise ValueError("Invalid temporary dataset dimensions.")
        return df, raw_payload
    except (ValueError, TypeError, json.JSONDecodeError):
        request.session.pop("vizora_cleaned_data", None)
        request.session.pop("vizora_merge_stats", None)
        return None, None


def upload_files(request):
    if request.method != "POST":
        return render(request, "datasets/workspace_page.html", {
            "active_page": "upload", "page_title": WORKSPACE_PAGES["upload"],
            "has_dataset": bool(request.session.get("vizora_cleaned_data")),
        })

    files = request.FILES.getlist("files")
    if len(files) < 2:
        messages.error(request, "Please select at least two project files.")
        return redirect("upload")

    try:
        merged_df, stats = build_merged_dataset(
            files, duplicate_columns=request.POST.get("duplicate_columns", "").strip()
        )
        raw_payload = merged_df.to_json(orient="records", date_format="iso")
        if len(raw_payload.encode("utf-8")) > MAX_TEMP_CHART_PAYLOAD:
            raise ValueError("The cleaned dataset is too large for temporary workspace processing. Please reduce the file size or row count.")

        # Session-only processing: no uploaded source workbook is written to Dataset storage.
        request.session["vizora_cleaned_data"] = raw_payload
        request.session["vizora_merge_stats"] = stats
        request.session.set_expiry(30 * 60)
        request.session.modified = True
        messages.success(request, "Files merged and cleaned. Review your Cleaning Report.")
        return redirect("cleaning_report")
    except ValueError as error:
        messages.error(request, str(error))
        return redirect("upload")
    except Exception:
        logger.exception("Multi-file merge and cleaning failed")
        messages.error(request, "Unable to process these files. Check the file formats and try again.")
        return redirect("upload")


def workspace_page(request, page):
    if page not in WORKSPACE_PAGES:
        raise Http404("Workspace page not found.")

    df, raw_payload = _get_workspace_dataframe(request)
    stats = request.session.get("vizora_merge_stats") or {}
    context = {
        "active_page": page,
        "page_title": WORKSPACE_PAGES[page],
        "has_dataset": df is not None,
        "merge_result": stats,
    }

    if df is not None:
        columns, numeric_columns = _column_choices(df)
        context["dashboard_insights"] = {
            "total_records": len(df),
            "total_columns": len(df.columns),
            "numeric_columns": len(numeric_columns),
            "categorical_columns": len(columns) - len(numeric_columns),
            "unique_values": int(sum(df[col].nunique(dropna=True) for col in df.columns)),
            "quality_score": stats.get("data_quality_score", 0),
            "quality_label": (
                "Excellent" if stats.get("data_quality_score", 0) >= 90
                else "Good" if stats.get("data_quality_score", 0) >= 75
                else "Needs review"
            ),
            "rows_removed": stats.get("rows_before", len(df)) - stats.get("rows_after", len(df)),
        }
        preview_df = df.head(100).astype(object).where(pd.notna(df.head(100)), None)
        context["preview"] = {
            "columns": columns,
            "records": preview_df.to_dict(orient="records"),
            "total_rows": len(df),
            "total_columns": len(columns),
        }
        # The template renders each row as a list of cell values.
        # Pass rows explicitly; Django templates cannot reliably index dicts by
        # a dynamically looped column name.
        context["preview_rows"] = preview_df.values.tolist()

        if page == "cleaning":
            context["missing_by_column"] = [
                {"name": str(col), "missing": int(df[col].isna().sum())}
                for col in df.columns if df[col].isna().any()
            ]
        elif page == "insights":
            context["ai_insights"] = _build_data_insights(df)
        elif page == "charts":
            context["auto_charts"] = _generate_automatic_charts(df)
            chart_form = ColumnSelectionForm(columns=columns, numeric_columns=numeric_columns)
            if request.method == "POST":
                chart_form = ColumnSelectionForm(
                    request.POST, columns=columns, numeric_columns=numeric_columns
                )
                if chart_form.is_valid():
                    values = chart_form.cleaned_data
                    result = generate_selected_data(
                        df=df, x_column=values["x_column"],
                        y_column=values["y_column"],
                        aggregation=values["aggregation"],
                        category_column=values["category_column"] or None,
                    )
                    context["custom_chart_url"] = generate_chart(
                        df=df, result=result,
                        x_column=values["x_column"], y_column=values["y_column"],
                        chart_type=values["chart_type"],
                        chart_title=values["chart_title"],
                        category_column=values["category_column"] or None,
                        aggregation=values["aggregation"],
                    )
                    context["chart_form"] = chart_form
                else:
                    messages.error(request, "Please check your chart settings.")
            else:
                context["chart_form"] = chart_form

    return render(request, "datasets/workspace_page.html", context)


def clear_workspace(request):
    if request.method != "POST":
        raise Http404("Use POST to clear the temporary workspace.")
    request.session.pop("vizora_cleaned_data", None)
    request.session.pop("vizora_merge_stats", None)
    messages.success(request, "Temporary workspace data cleared.")
    return redirect("dashboard")
