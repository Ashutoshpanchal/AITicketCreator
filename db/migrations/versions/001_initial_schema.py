"""Initial schema with planning, tasks, task_assignments, and jobs tables.

Revision ID: 001
Revises:
Create Date: 2026-04-05
"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create all tables and indexes."""
    # Create planning table
    op.create_table(
        "planning",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_name", sa.TEXT(), nullable=False),
        sa.Column("brief_doc", sa.TEXT(), nullable=False),
        sa.Column("brief_hash", sa.TEXT(), nullable=False, unique=True),
        sa.Column("version", sa.Integer(), server_default="1"),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("plan_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.String(50), server_default="pending", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["parent_id"], ["planning.id"], ondelete="SET NULL"),
    )
    op.create_index("idx_planning_hash", "planning", ["brief_hash"])
    op.create_index("idx_planning_project", "planning", ["project_name"])

    # Create tasks table
    op.create_table(
        "tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("planning_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("summary", sa.String(80), nullable=False),
        sa.Column("description", sa.TEXT(), nullable=True),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("priority", sa.String(20), nullable=True),
        sa.Column("story_points", sa.Integer(), nullable=True),
        sa.Column("sprint", sa.String(100), nullable=True),
        sa.Column("milestone", sa.String(100), nullable=True),
        sa.Column("labels", postgresql.ARRAY(sa.TEXT()), nullable=True),
        sa.Column("blocked_by", postgresql.ARRAY(postgresql.UUID()), nullable=True),
        sa.Column("assigned_to", sa.TEXT(), nullable=True),
        sa.Column("goodday_id", sa.TEXT(), nullable=True),
        sa.Column("status", sa.String(50), server_default="pending", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["planning_id"], ["planning.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_id"], ["tasks.id"], ondelete="SET NULL"),
    )
    op.create_index("idx_tasks_planning", "tasks", ["planning_id"])
    op.create_index("idx_tasks_parent", "tasks", ["parent_id"])
    op.create_index("idx_tasks_status", "tasks", ["status"])

    # Create task_assignments table
    op.create_table(
        "task_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_email", sa.TEXT(), nullable=False),
        sa.Column("role", sa.String(20), nullable=True),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
    )
    op.create_index("idx_assignments_task", "task_assignments", ["task_id"])

    # Create jobs table
    op.create_table(
        "jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("status", sa.String(20), nullable=True),
        sa.Column("result", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error", sa.TEXT(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("idx_jobs_status", "jobs", ["status"])


def downgrade() -> None:
    """Drop all tables and indexes."""
    op.drop_index("idx_jobs_status", table_name="jobs")
    op.drop_table("jobs")
    op.drop_index("idx_assignments_task", table_name="task_assignments")
    op.drop_table("task_assignments")
    op.drop_index("idx_tasks_status", table_name="tasks")
    op.drop_index("idx_tasks_parent", table_name="tasks")
    op.drop_index("idx_tasks_planning", table_name="tasks")
    op.drop_table("tasks")
    op.drop_index("idx_planning_project", table_name="planning")
    op.drop_index("idx_planning_hash", table_name="planning")
    op.drop_table("planning")
