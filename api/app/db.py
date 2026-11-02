from contextlib import contextmanager
import psycopg
from psycopg.rows import dict_row
from .config import DATABASE_URL
from .telemetry import safe_span


class MetadataCursor(psycopg.Cursor):
    def execute(self, query, params=None, *, prepare=None, binary=None):
        # Only a closed SQL verb vocabulary; never export statements/parameters.
        verb = query.lstrip().split(None, 1)[0].upper() if isinstance(query, str) and query.strip() else "OTHER"
        if verb not in {"SELECT", "INSERT", "UPDATE", "DELETE", "SET", "BEGIN", "COMMIT", "ROLLBACK"}:
            verb = "OTHER"
        with safe_span("db.query", **{"db.operation.name": verb}) as span:
            span.update_name("db." + verb)
            return super().execute(query, params, prepare=prepare, binary=binary)


@contextmanager
def transaction():
    # Short-lived transactions work with Supabase's transaction pooler.
    with safe_span("db.transaction"):
        with psycopg.connect(DATABASE_URL, row_factory=dict_row, cursor_factory=MetadataCursor, connect_timeout=5) as conn:
            yield conn
