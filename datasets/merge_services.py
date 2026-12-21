import os
import pandas as pd
from .services import read_dataset

ALLOWED_EXTENSIONS = {".xlsx", ".xls", ".csv"}
MAX_FILES = 10
MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_TOTAL_SIZE = 50 * 1024 * 1024
MAX_MERGED_ROWS = 100_000


def build_merged_dataset(files, missing_strategy="keep", duplicate_columns=""):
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
    missing_before = int(merged.isna().sum().sum())
    requested = [value.strip() for value in duplicate_columns.split(",") if value.strip()]
    if requested:
        lookup = {str(column).casefold(): str(column) for column in merged.columns}
        invalid = [value for value in requested if value.casefold() not in lookup]
        if invalid:
            raise ValueError("Unknown duplicate-check column(s): " + ", ".join(invalid))
        duplicate_subset = list(dict.fromkeys(lookup[value.casefold()] for value in requested))
    else:
        duplicate_subset = list(merged.columns)

    rows_before_missing_cleanup = len(merged)
    if missing_strategy == "drop":
        merged = merged.dropna(axis=0, how="any")
    elif missing_strategy == "fill":
        for column in merged.columns:
            series = merged[column]
            if not series.isna().any():
                continue
            if pd.api.types.is_numeric_dtype(series):
                fill_value = series.median()
            else:
                modes = series.mode(dropna=True)
                fill_value = modes.iloc[0] if not modes.empty else None
            if fill_value is not None:
                merged[column] = series.fillna(fill_value)
    elif missing_strategy != "keep":
        raise ValueError("Choose a valid missing-value cleaning method.")

    rows_after_missing_cleanup = len(merged)
    before_dedup = len(merged)
    merged = merged.drop_duplicates(subset=duplicate_subset, keep="first")
    stats = {
        "files_merged": len(files),
        "rows_before": rows_before,
        "rows_after": len(merged),
        "columns": len(merged.columns),
        "missing_before": missing_before,
        "missing_after": int(merged.isna().sum().sum()),
        "missing_rows_removed": rows_before_missing_cleanup - rows_after_missing_cleanup,
        "duplicates_removed": before_dedup - len(merged),
        "duplicate_columns": duplicate_subset,
        "file_names": [item.name for item in files],
    }
    return merged, stats
