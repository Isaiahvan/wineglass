import pandas as pd
from typing import Any


def ensure_pandas_df(df: Any) -> pd.DataFrame:
    """Convert Streamlit/Narwhals dataframes to pandas for downstream libraries."""
    if hasattr(df, "to_pandas"):
        return df.to_pandas()
    if isinstance(df, pd.DataFrame):
        return df
    return pd.DataFrame(df)

