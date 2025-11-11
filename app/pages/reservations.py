import streamlit as st
import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from app.middleware import require_authentication
from app.core.tenant_context import TenantContext
from app.components.ui import render_dashboard_page, format_dataframe_for_display
from app.db.database import get_cached_engine

st.set_page_config(page_title="Reservations • WineGlasses", layout="wide")

# Require authentication
require_authentication()

# Get organization context
organization_id = TenantContext.require_organization()

# Shared layout
render_dashboard_page(
    "Reservations",
    "View reservations by date range from your organization's data. Use Settings to sync data.",
)


@st.cache_data(show_spinner=False, ttl=60)
def load_reservations_snapshot(org_id: str | None) -> pd.DataFrame:
    engine = get_cached_engine()
    try:
        with engine.begin() as conn:
            try:
                return pd.read_sql_query(
                    text("""
                        SELECT start, end, status, occupants, tastingRoomName, areaName, firstName, lastName, email, phone
                        FROM reservations 
                        WHERE organization_id = :org_id
                        ORDER BY start DESC
                    """),
                    conn,
                    params={"org_id": org_id},
                )
            except OperationalError:
                return pd.read_sql_query(
                    text("""
                        SELECT start, end, status, occupants, tastingRoomName, areaName, firstName, lastName, email, phone
                        FROM reservations ORDER BY start DESC
                    """),
                    conn,
                )
    except OperationalError:
        return pd.DataFrame(
            columns=[
                "start",
                "end",
                "status",
                "occupants",
                "tastingRoomName",
                "areaName",
                "firstName",
                "lastName",
                "email",
                "phone",
            ]
        )


df = load_reservations_snapshot(organization_id)

if df.empty:
    st.info("No reservations data available. Go to Settings and sync your data.")

df_formatted = format_dataframe_for_display(df)
st.dataframe(df_formatted, use_container_width=True)

