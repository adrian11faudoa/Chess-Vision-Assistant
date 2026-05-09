"""Initial schema

Revision ID: 001_initial
Revises:
Create Date: 2024-01-01 00:00:00
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = '001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'game_sessions',
        sa.Column('id', UUID(as_uuid=False), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('name', sa.String(256), nullable=True),
        sa.Column('pgn', sa.Text, nullable=True),
        sa.Column('metadata', sa.JSON, nullable=True),
    )

    op.create_table(
        'analysis_jobs',
        sa.Column('id', UUID(as_uuid=False), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.Column('image_url', sa.String(1024), nullable=False),
        sa.Column('image_hash', sa.String(64), nullable=False, index=True),
        sa.Column('source_type', sa.String(32), nullable=False),
        sa.Column('platform_hint', sa.String(32), nullable=True),
        sa.Column('status', sa.String(32), nullable=False, default='queued', index=True),
        sa.Column('celery_task_id', sa.String(64), nullable=True, index=True),
        sa.Column('processing_ms', sa.Integer, nullable=True),
        sa.Column('error_message', sa.Text, nullable=True),
        sa.Column('board_detected', sa.Boolean, default=False),
        sa.Column('board_corners', sa.JSON, nullable=True),
        sa.Column('perspective_corrected_url', sa.String(1024), nullable=True),
        sa.Column('fen', sa.String(256), nullable=True),
        sa.Column('turn', sa.String(1), nullable=True),
        sa.Column('castling_rights', sa.String(8), nullable=True),
        sa.Column('orientation', sa.String(8), nullable=True),
        sa.Column('piece_confidence', sa.Float, nullable=True),
        sa.Column('best_move_uci', sa.String(8), nullable=True),
        sa.Column('best_move_san', sa.String(16), nullable=True),
        sa.Column('evaluation_cp', sa.Integer, nullable=True),
        sa.Column('evaluation_mate', sa.Integer, nullable=True),
        sa.Column('depth_reached', sa.Integer, nullable=True),
        sa.Column('candidate_moves', sa.JSON, nullable=True),
        sa.Column('threats', sa.JSON, nullable=True),
        sa.Column('game_id', UUID(as_uuid=False), sa.ForeignKey('game_sessions.id'), nullable=True),
    )

    op.create_table(
        'piece_detections',
        sa.Column('id', UUID(as_uuid=False), primary_key=True),
        sa.Column('job_id', UUID(as_uuid=False), sa.ForeignKey('analysis_jobs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('square', sa.String(2), nullable=False),
        sa.Column('piece_type', sa.String(2), nullable=False),
        sa.Column('confidence', sa.Float, nullable=False),
        sa.Column('bbox_x', sa.Float, nullable=False, default=0),
        sa.Column('bbox_y', sa.Float, nullable=False, default=0),
        sa.Column('bbox_w', sa.Float, nullable=False, default=0),
        sa.Column('bbox_h', sa.Float, nullable=False, default=0),
    )

    op.create_index('ix_piece_detections_job_id', 'piece_detections', ['job_id'])


def downgrade() -> None:
    op.drop_table('piece_detections')
    op.drop_table('analysis_jobs')
    op.drop_table('game_sessions')
