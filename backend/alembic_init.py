"""Alembic migration initialization script"""

import os
import sys
from alembic import config as alembic_config
from alembic.runtime.migration import MigrationContext
from alembic.operations import Operations

def init_alembic():
    """Initialize Alembic configuration"""
    return alembic_config.Config("alembic.ini")

def get_migration_context():
    """Get migration context for manual operations"""
    from app.database import engine
    with engine.begin() as connection:
        ctx = MigrationContext.configure(connection)
        return ctx, Operations(ctx)
