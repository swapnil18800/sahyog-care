from contextlib import contextmanager
import psycopg
from psycopg.rows import dict_row
from .config import DATABASE_URL


@contextmanager
def transaction():
    # Short-lived transactions work with Supabase's transaction pooler.
    with psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=5) as conn:
        yield conn
