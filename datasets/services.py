
import os
import pandas as pd


def read_dataset(file):

    ext = os.path.splitext(file.name)[1].lower()

    file.seek(0)

    if ext == ".csv":

        try:
            df = pd.read_csv(file)

        except UnicodeDecodeError:
            file.seek(0)
            df = pd.read_csv(file, encoding="latin-1")

    elif ext in [".xlsx", ".xls"]:

        df = pd.read_excel(file)

    else:
        raise ValueError("Unsupported file format.")

    if df.empty:
        raise ValueError("The uploaded file contains no data.")

    if len(df.columns) > 100:
        raise ValueError("Maximum 100 columns allowed.")

    if len(df) > 100000:
        raise ValueError("Maximum 100,000 rows allowed.")

    # Clean column names
    df.columns = [
        str(column).strip()
        for column in df.columns
    ]

    if df.columns.duplicated().any():
        raise ValueError("Duplicate column names detected.")

    return df


def get_dataset_preview(df, limit=100):

    preview = df.head(limit)

    records = preview.to_json(
        orient="records",
        date_format="iso",
        force_ascii=False
    )

    return {
        "columns": list(df.columns),
        "records": records,
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "data_types": {
            str(column): str(dtype)
            for column, dtype in df.dtypes.items()
        }
    }
