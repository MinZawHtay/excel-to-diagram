
import os
from django import forms


CHART_TYPES = [
    ("bar", "Bar Chart"),
    ("line", "Line Chart"),
    ("pie", "Pie Chart"),
    ("scatter", "Scatter Plot"),
    ("histogram", "Histogram"),
    ("area", "Area Chart"),
    ("box", "Box Plot"),
    ("heatmap", "Heatmap"),
]


AGGREGATION_CHOICES = [
    ("sum", "Sum"),
    ("mean", "Average"),
    ("count", "Count"),
    ("min", "Minimum"),
    ("max", "Maximum"),
]


class DatasetUploadForm(forms.Form):

    file = forms.FileField(
        label="Choose Excel or CSV File",
        widget=forms.ClearableFileInput(attrs={
            "accept": ".xlsx,.xls,.csv",
            "class": "file-input",
            "id": "id_file",
        })
    )

    def clean_file(self):
        file = self.cleaned_data["file"]

        allowed_extensions = [".xlsx", ".xls", ".csv"]
        ext = os.path.splitext(file.name)[1].lower()

        if ext not in allowed_extensions:
            raise forms.ValidationError(
                "Only XLSX, XLS and CSV files are allowed."
            )

        if file.size > 10 * 1024 * 1024:
            raise forms.ValidationError(
                "Maximum file size is 10 MB."
            )

        if file.size == 0:
            raise forms.ValidationError("Uploaded file is empty.")

        return file


class ColumnSelectionForm(forms.Form):

    dataset_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput()
    )

    x_column = forms.ChoiceField(
        label="X-Axis Column",
        choices=[],
    )

    y_column = forms.ChoiceField(
        label="Y-Axis Column",
        choices=[],
    )

    category_column = forms.ChoiceField(
        label="Category Column",
        required=False,
        choices=[],
    )

    aggregation = forms.ChoiceField(
        label="Aggregation",
        choices=AGGREGATION_CHOICES,
        initial="sum",
    )

    chart_type = forms.ChoiceField(
        label="Chart Type",
        choices=CHART_TYPES,
        initial="bar",
    )

    chart_title = forms.CharField(
        label="Chart Title",
        required=False,
        max_length=120,
        widget=forms.TextInput(attrs={
            "placeholder": "Enter your chart title",
        }),
    )

    def __init__(
        self,
        *args,
        columns=None,
        numeric_columns=None,
        **kwargs
    ):
        super().__init__(*args, **kwargs)

        columns = columns or []
        numeric_columns = numeric_columns or []

        self.fields["x_column"].choices = [
            (column, column) for column in columns
        ]

        # Y-axis supports numeric and categorical/text columns.
        self.numeric_columns = set(numeric_columns)
        self.fields["y_column"].choices = [
            (column, column) for column in columns
        ]

        self.fields["category_column"].choices = [
            ("", "No Category"),
            *[(column, column) for column in columns],
        ]

    def clean(self):
        cleaned_data = super().clean()

        x_column = cleaned_data.get("x_column")
        y_column = cleaned_data.get("y_column")
        category_column = cleaned_data.get("category_column")

        if x_column and y_column and x_column == y_column:
            self.add_error(
                "y_column",
                "X-Axis and Y-Axis must be different columns."
            )

        if category_column and category_column == y_column:
            self.add_error(
                "category_column",
                "Category and Y-Axis must be different columns."
            )

        aggregation = cleaned_data.get("aggregation")
        if y_column and y_column not in getattr(self, "numeric_columns", set()):
            if aggregation != "count":
                self.add_error(
                    "aggregation",
                    "Text columns support Count aggregation only. Please choose Count."
                )

        return cleaned_data
