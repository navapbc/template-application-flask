import logging

# Every module of models must be imported here (and added to __all__), as importing a
# module is what adds its tables to the metadata below, and registers its lookup tables.
from . import base, lookup_models, user_models

logger = logging.getLogger(__name__)

# Re-export metadata
# This is used by Alembic to autogenerate migrations (see migrations/env.py),
# and by tests to create the test database.
metadata = base.metadata

__all__ = ["metadata", "user_models", "lookup_models"]
