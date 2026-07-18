import sqlite3
import os
import pandas as pd
import streamlit as st

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "placemux.db")


def get_conn():
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(
            "placemux.db not found. Run `python data/generate_data.py` first "
            "(the Home page also offers a one-click button to do this)."
        )
    return sqlite3.connect(DB_PATH, check_same_thread=False)


@st.cache_data(show_spinner=False)
def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    conn = get_conn()
    try:
        df = pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()
    return df


def db_exists() -> bool:
    return os.path.exists(DB_PATH)


def db_last_modified():
    if db_exists():
        return os.path.getmtime(DB_PATH)
    return None
