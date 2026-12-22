import os
import pandas as pd
from .services import read_dataset

ALLOWED_EXTENSIONS = {".xlsx", ".xls", ".csv"}
MAX_FILES = 10
MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_TOTAL_SIZE = 50 * 1024 * 1024
MAX_MERGED_ROWS = 100_000


def build_merged_dataset(files, duplicate_columns=""):
    """Merge uploaded spreadsheets and automatically clean the combined data."""
    if len(files) < 2:
        raise ValueError("Please select at least two files.")
    if len(files) > MAX_FILES:
        raise ValueError(f"You can merge up to {MAX_FILES} files at once.")

    total_size = 0
    frames = []
    canonical_columns = {}

    for uploaded_file in files:
        extension = os.path.splitext(uploaded_file.name)[1].lower()
        if extension not in ALLOWED_EXTENSIONS:
            raise ValueError(f"{uploaded_file.name}: only XLSX, XLS and CSV files are allowed.")
        if uploaded_file.size <= 0:
            raise ValueError(f"{uploaded_file.name}: the file is empty.")
        if uploaded_file.size > MAX_FILE_SIZE:
            raise ValueError(f"{uploaded_file.name}: maximum file size is 10 MB.")
        total_size += uploaded_file.size
        if total_size > MAX_TOTAL_SIZE:
            raise ValueError("The combined upload size cannot exceed 50 MB.")

        frame = read_dataset(uploaded_file)
        rename_map = {}
        seen = set()
        for column in frame.columns:
            normalized = str(column).strip().casefold()
            if not normalized:
                raise ValueError(f"{uploaded_file.name}: column names cannot be empty.")
            if normalized in seen:
                raise ValueError(f"{uploaded_file.name}: duplicate column names ignoring case.")
            seen.add(normalized)
            rename_map[column] = canonical_columns.setdefault(normalized, str(column).strip())
        frames.append(frame.rename(columns=rename_map))

    merged = pd.concat(frames, ignore_index=True, sort=False)
    if len(merged) > MAX_MERGED_ROWS:
        raise ValueError(f"The merged dataset cannot exceed {MAX_MERGED_ROWS:,} rows.")

    rows_before = len(merged)
    columns_before = len(merged.columns)

    # Treat whitespace-only cells as missing values before cleaning.
    for column in merged.columns:
        if pd.api.types.is_object_dtype(merged[column]) or pd.api.types.is_string_dtype(merged[column]):
            merged[column] = merged[column].replace(r"^\s*$", pd.NA, regex=True)

    missing_before = int(merged.isna().sum().sum())
    empty_columns = [column for column in merged.columns if merged[column].isna().all()]
    if empty_columns:
        merged = merged.drop(columns=empty_columns)

    missing_filled = 0
    for column in merged.columns:
        series = merged[column]
        missing_count = int(series.isna().sum())
        if not missing_count:
            continue
        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            fill_value = series.median()
        else:
            modes = series.mode(dropna=True)
            fill_value = modes.iloc[0] if not modes.empty else None
        if fill_value is not None:
            merged[column] = series.fillna(fill_value)
            missing_filled += missing_count

    missing_after_fill = int(merged.isna().sum().sum())
    # Rows still missing a value (for example an all-null column after removal) cannot be charted reliably.
    rows_before_missing_cleanup = len(merged)
    merged = merged.dropna(axis=0, how="any")
    missing_rows_removed = rows_before_missing_cleanup - len(merged)

    requested = [value.strip() for value in duplicate_columns.split(",") if value.strip()]
    if requested:
        lookup = {str(column).casefold(): str(column) for column in merged.columns}
        invalid = [value for value in requested if value.casefold() not in lookup]
        if invalid:
            raise ValueError("Unknown duplicate-check column(s): " + ", ".join(invalid))
        duplicate_subset = list(dict.fromkeys(lookup[value.casefold()] for value in requested))
    else:
        duplicate_subset = list(merged.columns)

    before_dedup = len(merged)
    merged = merged.drop_duplicates(subset=duplicate_subset, keep="first")

    stats = {
        "files_merged": len(files),
        "rows_before": rows_before,
        "rows_after": len(merged),
        "columns": len(merged.columns),
        "columns_before": columns_before,
        "empty_columns_removed": len(empty_columns),
        "empty_column_names": empty_columns,
        "missing_before": missing_before,
        "missing_filled": missing_filled,
        "missing_after": int(merged.isna().sum().sum()),
        "missing_rows_removed": missing_rows_removed,
        "duplicates_removed": before_dedup - len(merged),
        "duplicate_columns": duplicate_subset,
        "file_names": [item.name for item in files],
        "data_quality_score": round(
            max(0, min(100, (
                1 - (missing_before / max(rows_before * max(columns_before, 1), 1))
            ) * 100 - (
                (before_dedup - len(merged)) / max(rows_before, 1) * 40
            ))),
            1,
        ),
    }
    if merged.empty:
        raise ValueError("Automatic cleaning removed all rows. Please review the uploaded files.")
    return merged, stats
