"""Open the DuckDB database and (re)create the analysis views from sql/views.sql."""
import duckdb

import config

DB_PATH = config.PROCESSED_DIR / "tenders.duckdb"
VIEWS_SQL = config.ROOT / "sql" / "views.sql"


def connect():
    con = duckdb.connect(str(DB_PATH))
    con.execute(VIEWS_SQL.read_text(encoding="utf-8"))
    return con


def query(sql, con=None):
    """Run SQL and return a pandas DataFrame."""
    own = con is None
    con = con or connect()
    df = con.sql(sql).df()
    if own:
        con.close()
    return df
