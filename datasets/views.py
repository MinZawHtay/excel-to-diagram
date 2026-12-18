
import json
import logging

import pandas as pd

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages

from .models import Dataset
from .forms import DatasetUploadForm, ColumnSelectionForm

from .services import read_dataset, get_dataset_preview

from .chart_services import (
    generate_selected_data,
    get_selection_preview,
    generate_chart,
)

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
    }

    dataset = None

    # ==========================================
    # UPLOAD DATASET
    # ==========================================

    if request.method == "POST" and request.POST.get("action") == "upload":

        form = DatasetUploadForm(
            request.POST,
            request.FILES,
        )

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

                messages.success(
                    request,
                    "Dataset uploaded successfully!"
                )

                return redirect("home")

            except Exception:
                logger.exception("Dataset upload failed")

                messages.error(
                    request,
                    "Unable to process the uploaded file."
                )

    # ==========================================
    # PROCESS DATA AND GENERATE CHART
    # ==========================================

    if (
        request.method == "POST"
        and request.POST.get("action") == "select_columns"
    ):

        dataset = get_object_or_404(
            Dataset,
            pk=request.POST.get("dataset_id"),
        )

        try:

            with dataset.file.open("rb") as file:
                df = read_dataset(file)

            columns = [str(column) for column in df.columns]

            numeric_columns = [
                str(column)
                for column in df.columns
                if (
                    pd.api.types.is_numeric_dtype(df[column])
                    and not pd.api.types.is_bool_dtype(df[column])
                )
            ]

            column_form = ColumnSelectionForm(
                request.POST,
                columns=columns,
                numeric_columns=numeric_columns,
            )

            context["column_form"] = column_form

            if column_form.is_valid():

                x_column = column_form.cleaned_data["x_column"]
                y_column = column_form.cleaned_data["y_column"]

                category_column = (
                    column_form.cleaned_data["category_column"] or None
                )

                aggregation = column_form.cleaned_data["aggregation"]
                chart_type = column_form.cleaned_data["chart_type"]
                chart_title = column_form.cleaned_data["chart_title"]

                # ==========================================
                # PROCESS SELECTED DATA
                # ==========================================

                result = generate_selected_data(
                    df=df,
                    x_column=x_column,
                    y_column=y_column,
                    aggregation=aggregation,
                    category_column=category_column,
                )

                selection_preview = get_selection_preview(result)

                context["selection_preview"] = {
                    "columns": selection_preview["columns"],
                    "records": json.loads(selection_preview["records"]),
                    "total_rows": selection_preview["total_rows"],
                }

                # ==========================================
                # GENERATE CHART
                # ==========================================

                chart_url = generate_chart(
                    df=df,
                    result=result,
                    x_column=x_column,
                    y_column=y_column,
                    chart_type=chart_type,
                    chart_title=chart_title,
                    category_column=category_column,
                )

                context["chart_url"] = chart_url

                # ==========================================
                # RESULT INFORMATION
                # ==========================================

                context["selection_result"] = {
                    "x_column": x_column,
                    "y_column": y_column,
                    "category_column": category_column,
                    "aggregation": aggregation,
                    "chart_type": chart_type,
                    "chart_title": chart_title,
                }

                messages.success(
                    request,
                    "Data processed and chart generated successfully!"
                )

            else:

                messages.error(
                    request,
                    "Please correct the chart configuration."
                )

        except ValueError as error:

            logger.warning(
                "Chart generation validation failed: %s",
                error,
            )

            messages.error(request, str(error))

        except Exception:

            logger.exception("Chart generation failed")

            messages.error(
                request,
                "Unable to generate the chart. Please check the server logs."
            )

    # ==========================================
    # LOAD LATEST DATASET
    # ==========================================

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
                str(column)
                for column in df.columns
                if (
                    pd.api.types.is_numeric_dtype(df[column])
                    and not pd.api.types.is_bool_dtype(df[column])
                )
            ]

            if context["column_form"] is None:

                context["column_form"] = ColumnSelectionForm(
                    columns=columns,
                    numeric_columns=numeric_columns,
                    initial={
                        "dataset_id": dataset.id,
                    },
                )

        except Exception:

            logger.exception("Unable to load dataset")

            messages.error(
                request,
                "Unable to load the selected dataset."
            )

    return render(
        request,
        "datasets/home.html",
        context,
    )
