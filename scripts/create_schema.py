from sqlalchemy import text

from app.db import engine
from app.models import Base

# история только пополняется: UPDATE и DELETE запрещены на уровне БД
APPEND_ONLY_SQL = (
    """
    CREATE OR REPLACE FUNCTION forbid_history_change() RETURNS trigger AS $$
    BEGIN
        RAISE EXCEPTION 'history is append-only';
    END;
    $$ LANGUAGE plpgsql
    """,
    """
    CREATE OR REPLACE TRIGGER history_append_only
    BEFORE UPDATE OR DELETE ON purchase_request_history
    FOR EACH ROW EXECUTE FUNCTION forbid_history_change()
    """,
)


def main() -> None:
    with engine.begin() as connection:
        Base.metadata.create_all(connection)
        for statement in APPEND_ONLY_SQL:
            connection.execute(text(statement))
    print("Schema is ready")


if __name__ == "__main__":
    main()
