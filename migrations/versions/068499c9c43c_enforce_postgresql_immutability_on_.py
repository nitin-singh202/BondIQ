"""enforce postgresql immutability on market data tables

Revision ID: 068499c9c43c
Revises: 36c7d0298ff7
Create Date: 2026-12-05 16:01:53.302341

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = '068499c9c43c'
down_revision: str | Sequence[str] | None = '36c7d0298ff7'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


IMMUTABLE_TABLES = (
    "market_data_observations",
    "yield_curves",
    "yield_curve_nodes",
    "credit_spread_observations",
    "market_data_snapshots",
    "snapshot_curve_links",
    "snapshot_observation_links",
)


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION bondiq_prevent_immutable_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'Immutable historical table "%" does not allow % operations',
                TG_TABLE_NAME, TG_OP
                USING ERRCODE = 'restrict_violation';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table_name in IMMUTABLE_TABLES:
        op.execute(
            f"""
            CREATE TRIGGER trg_{table_name}_immutable
            BEFORE UPDATE OR DELETE ON {table_name}
            FOR EACH ROW
            EXECUTE FUNCTION bondiq_prevent_immutable_mutation();
            """
        )


def downgrade() -> None:
    for table_name in reversed(IMMUTABLE_TABLES):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table_name}_immutable ON {table_name};")
    op.execute("DROP FUNCTION IF EXISTS bondiq_prevent_immutable_mutation();")
