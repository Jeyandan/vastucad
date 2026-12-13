"""Initial VastuCAD schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-13
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("org_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), default="architect"),
        sa.Column("language_pref", sa.String(8), default="en"),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "projects",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("org_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("created_by", sa.String(64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), default=""),
        sa.Column("building_type", sa.String(64), default="residential_house"),
        sa.Column("creation_method", sa.String(32), default="generated"),
        sa.Column("local_body", sa.String(64), default="corporation"),
        sa.Column("location", sa.String(255), default="Chennai, Tamil Nadu"),
        sa.Column("status", sa.String(32), default="draft"),
        sa.Column("is_deleted", sa.Boolean(), default=False),
        sa.Column("geometry_json", sa.JSON(), nullable=False),
        sa.Column("compliance_summary", sa.JSON(), default={}),
        sa.Column("vastu_summary", sa.JSON(), default={}),
        sa.Column("current_revision", sa.Integer(), default=1),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "project_revisions",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("project_id", sa.String(64), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(500), default="Autosave"),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("geometry_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "regulatory_rules",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("rule_code", sa.String(64), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("source_document", sa.String(255), nullable=False),
        sa.Column("page_number", sa.String(32), nullable=False),
        sa.Column("effective_date", sa.String(32), nullable=False),
        sa.Column("jurisdiction", sa.String(128), nullable=False),
        sa.Column("occupancy", sa.String(128), nullable=False),
        sa.Column("applicability", sa.Text(), nullable=False),
        sa.Column("parameter_name", sa.String(128), nullable=False),
        sa.Column("permitted_value", sa.String(255), nullable=False),
        sa.Column("unit", sa.String(32), nullable=False),
        sa.Column("exceptions", sa.Text(), default=""),
        sa.Column("verification_status", sa.String(64), default="verified_from_gazette"),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("supersedes_rule_code", sa.String(64), default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "uploaded_assets",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("org_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("project_id", sa.String(64), nullable=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(128), nullable=False),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("size_bytes", sa.Integer(), default=0),
        sa.Column("uploaded_by", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "background_jobs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("org_id", sa.String(64), nullable=False),
        sa.Column("job_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), default="pending"),
        sa.Column("result_json", sa.JSON(), default={}),
        sa.Column("error_message", sa.Text(), default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("background_jobs")
    op.drop_table("uploaded_assets")
    op.drop_table("regulatory_rules")
    op.drop_table("project_revisions")
    op.drop_table("projects")
    op.drop_table("users")
    op.drop_table("organizations")
