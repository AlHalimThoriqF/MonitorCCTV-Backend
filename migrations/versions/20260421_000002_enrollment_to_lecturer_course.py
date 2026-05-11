"""change enrollment relation to lecturer-course

Revision ID: 20260421_000002
Revises: 20260421_000001
Create Date: 2026-04-21 14:05:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260421_000002"
down_revision = "20260421_000001"
branch_labels = None
depends_on = None


def _find_constraint_name(inspector, table_name: str, constrained_column: str, kind: str) -> str | None:
    if kind == "foreign_key":
        for constraint in inspector.get_foreign_keys(table_name):
            if constraint.get("constrained_columns") == [constrained_column]:
                return constraint.get("name")
        return None

    if kind == "unique":
        for constraint in inspector.get_unique_constraints(table_name):
            if constraint.get("column_names") == [constrained_column, "course_id"]:
                return constraint.get("name")
        return None

    return None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("enrollments")}

    if "student_id" not in columns or "lecturer_id" in columns:
        return

    fk_name = _find_constraint_name(inspector, "enrollments", "student_id", "foreign_key")
    unique_name = _find_constraint_name(inspector, "enrollments", "student_id", "unique")

    if fk_name:
        op.drop_constraint(fk_name, "enrollments", type_="foreignkey")
    if unique_name:
        op.drop_constraint(unique_name, "enrollments", type_="unique")

    op.alter_column("enrollments", "student_id", new_column_name="lecturer_id", existing_type=sa.String(length=36), existing_nullable=False)
    op.create_foreign_key("fk_enrollments_lecturer_id_users", "enrollments", "users", ["lecturer_id"], ["id"])
    op.create_unique_constraint("unique_lecturer_course", "enrollments", ["lecturer_id", "course_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("enrollments")}

    if "lecturer_id" not in columns or "student_id" in columns:
        return

    fk_name = _find_constraint_name(inspector, "enrollments", "lecturer_id", "foreign_key")
    unique_name = _find_constraint_name(inspector, "enrollments", "lecturer_id", "unique")

    if fk_name:
        op.drop_constraint(fk_name, "enrollments", type_="foreignkey")
    if unique_name:
        op.drop_constraint(unique_name, "enrollments", type_="unique")

    op.alter_column("enrollments", "lecturer_id", new_column_name="student_id", existing_type=sa.String(length=36), existing_nullable=False)
    op.create_foreign_key("fk_enrollments_student_id_users", "enrollments", "users", ["student_id"], ["id"])
    op.create_unique_constraint("unique_student_course", "enrollments", ["student_id", "course_id"])
