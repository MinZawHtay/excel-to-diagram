import json
import logging
import uuid
from io import BytesIO

import pandas as pd

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages

from .models import Dataset
from .forms import DatasetUploadForm, ColumnSelectionForm
from .services import read_dataset, get_dataset_preview
from .merge_services import build_merged_dataset
from .chart_services import generate_selected_data, get_selection_preview, generate_chart

logger = logging.getLogger(__name__)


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
    }
    dataset = None

    if request.method == "POST" and request.POST.get("action") == "merge_clean":
        uploaded_files = request.FILES.getlist("files")
        try:
            merged_df, stats = build_merged_dataset(
                uploaded_files,
                missing_strategy=request.POST.get("missing_strategy", "drop"),
                duplicate_columns=request.POST.get("duplicate_columns", "").strip(),
            )
            output = BytesIO()
            merged_df.to_excel(output, index=False, engine="openpyxl")
            previous_export = request.session.get("vizora_merged_export")
            if previous_export and default_storage.exists(previous_export):
                default_storage.delete(previous_export)
            export_path = default_storage.save(
                f"exports/vizora-merged-{uuid.uuid4().hex}.xlsx",
                ContentFile(output.getvalue()),
            )
            request.session["vizora_merged_export"] = export_path
            request.session.modified = True

            preview = get_dataset_preview(merged_df)
            records = preview["records"]
            if isinstance(records, str):
                records = json.loads(records)
            context["merge_result"] = stats
            context["merge_preview"] = {
                "columns": preview["columns"],
                "records": records,
                "total_rows": preview["total_rows"],
                "total_columns": preview["total_columns"],
            }
            messages.success(request, "Files merged and cleaned. Your original files were not changed.")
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
                return redirect("home")
            except Exception:
                logger.exception("Dataset upload failed")
                messages.error(request, "Unable to process the uploaded file.")

    if request.method == "POST" and request.POST.get("action") == "select_columns":
        dataset = get_object_or_404(Dataset, pk=request.POST.get("dataset_id"))
        try:
            with dataset.file.open("rb") as file:
                df = read_dataset(file)
            columns = [str(column) for column in df.columns]
            numeric_columns = [
                str(column) for column in df.columns
                if pd.api.types.is_numeric_dtype(df[column])
                and not pd.api.types.is_bool_dtype(df[column])
            ]
            column_form = ColumnSelectionForm(request.POST, columns=columns, numeric_columns=numeric_columns)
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
                    category_column=category_column,
                )
                context["selection_result"] = {
                    "x_column": x_column,
                    "y_column": y_column,
                    "category_column": category_column,
                    "aggregation": aggregation,
                    "chart_type": chart_type,
                    "chart_title": chart_title,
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

    if dataset is None:
        dataset = Dataset.objects.order_by("-created_at").first()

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
                "columns": preview["columns"],
                "records": records,
                "total_rows": preview["total_rows"],
                "total_columns": preview["total_columns"],
                "data_types": preview["data_types"],
            }
            columns = [str(column) for column in df.columns]
            numeric_columns = [
                str(column) for column in df.columns
                if pd.api.types.is_numeric_dtype(df[column])
                and not pd.api.types.is_bool_dtype(df[column])
            ]
            if context["column_form"] is None:
                context["column_form"] = ColumnSelectionForm(
                    columns=columns,
                    numeric_columns=numeric_columns,
                    initial={"dataset_id": dataset.id},
                )
        except Exception:
            logger.exception("Unable to load dataset")
            messages.error(request, "Unable to load the selected dataset.")

    return render(request, "datasets/home.html", context)


def download_merged(request):
    export_path = request.session.get("vizora_merged_export")
    if not export_path or not default_storage.exists(export_path):
        raise Http404("Your merged export is no longer available. Please run the merge again.")
    try:
        file_handle = default_storage.open(export_path, "rb")
    except Exception as error:
        logger.exception("Unable to open merged export")
        raise Http404("The merged export could not be opened.") from error
    return FileResponse(
        file_handle,
        as_attachment=True,
        filename="vizora-cleaned-merged-data.xlsx",
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
