"""append-only audit and decision history"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLES = ("audit_events", "decisions")


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION forbid_history_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only', TG_TABLE_NAME;
        END $$
    """)
    for table in TABLES:
        op.execute(f"CREATE TRIGGER {table}_row BEFORE UPDATE OR DELETE ON {table} "
                   "FOR EACH ROW EXECUTE FUNCTION forbid_history_change()")
        op.execute(f"CREATE TRIGGER {table}_truncate BEFORE TRUNCATE ON {table} "
                   "FOR EACH STATEMENT EXECUTE FUNCTION forbid_history_change()")


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"DROP TRIGGER {table}_row ON {table}")
        op.execute(f"DROP TRIGGER {table}_truncate ON {table}")
    op.execute("DROP FUNCTION forbid_history_change()")
