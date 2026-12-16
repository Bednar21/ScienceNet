"""Schemat początkowy: zdjęcia NASA, zapamiętane strony wyszukiwania, biblioteka.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-16
"""

import sqlalchemy as sa

from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "images",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nasa_id", sa.String(200), nullable=False),
        sa.Column("title", sa.String(1000), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("date_created", sa.String(64)),
        sa.Column("center", sa.String(100)),
        sa.Column("keywords", sa.JSON(), nullable=False),
        sa.Column("photographer", sa.String(500)),
        sa.Column("secondary_creator", sa.String(500)),
        sa.Column("location", sa.String(500)),
        sa.Column("variants", sa.JSON(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_images"),
        sa.UniqueConstraint("nasa_id", name="uq_images_nasa_id"),
    )

    op.create_table(
        "search_pages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("cache_key", sa.String(600), nullable=False),
        sa.Column("query", sa.String(200), nullable=False),
        sa.Column("media_type", sa.String(20), nullable=False),
        sa.Column("year_start", sa.Integer()),
        sa.Column("year_end", sa.Integer()),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("page_size", sa.Integer(), nullable=False),
        sa.Column("total_hits", sa.Integer(), nullable=False),
        sa.Column("item_count", sa.Integer(), nullable=False),
        sa.Column("skipped_count", sa.Integer(), nullable=False),
        sa.Column("is_complete", sa.Boolean(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime()),
        sa.PrimaryKeyConstraint("id", name="pk_search_pages"),
        sa.UniqueConstraint("cache_key", name="uq_search_pages_cache_key"),
        sa.CheckConstraint("page >= 1", name="ck_search_pages_page_positive"),
        sa.CheckConstraint(
            "page_size >= 1 AND page_size <= 50", name="ck_search_pages_page_size_range"
        ),
        sa.CheckConstraint("total_hits >= 0", name="ck_search_pages_total_hits_nonneg"),
    )
    op.create_index("ix_search_pages_query", "search_pages", ["query"])

    op.create_table(
        "search_page_items",
        sa.Column("search_page_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("image_id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("search_page_id", "position", name="pk_search_page_items"),
        sa.ForeignKeyConstraint(
            ["search_page_id"], ["search_pages.id"], ondelete="CASCADE",
            name="fk_search_page_items_search_page_id_search_pages",
        ),
        sa.ForeignKeyConstraint(
            ["image_id"], ["images.id"], ondelete="RESTRICT",
            name="fk_search_page_items_image_id_images",
        ),
        sa.UniqueConstraint("search_page_id", "image_id", name="uq_search_page_items_page_image"),
        sa.CheckConstraint("position >= 0", name="ck_search_page_items_position_nonneg"),
    )
    op.create_index("ix_search_page_items_image_id", "search_page_items", ["image_id"])

    op.create_table(
        "tags",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(40), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_tags"),
        sa.UniqueConstraint("name", name="uq_tags_name"),
    )

    op.create_table(
        "entries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("note", sa.Text()),
        sa.Column("image_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_entries"),
        sa.ForeignKeyConstraint(
            ["image_id"], ["images.id"], ondelete="RESTRICT", name="fk_entries_image_id_images"
        ),
    )
    op.create_index("ix_entries_title", "entries", ["title"])
    op.create_index("ix_entries_image_id", "entries", ["image_id"])

    op.create_table(
        "entry_tags",
        sa.Column("entry_id", sa.Integer(), nullable=False),
        sa.Column("tag_id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("entry_id", "tag_id", name="pk_entry_tags"),
        sa.ForeignKeyConstraint(
            ["entry_id"], ["entries.id"], ondelete="CASCADE", name="fk_entry_tags_entry_id_entries"
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"], ["tags.id"], ondelete="CASCADE", name="fk_entry_tags_tag_id_tags"
        ),
    )
    op.create_index("ix_entry_tags_tag_id", "entry_tags", ["tag_id"])


def downgrade() -> None:
    op.drop_table("entry_tags")
    op.drop_table("entries")
    op.drop_table("tags")
    op.drop_table("search_page_items")
    op.drop_table("search_pages")
    op.drop_table("images")
