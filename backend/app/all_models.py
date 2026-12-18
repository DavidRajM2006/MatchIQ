"""Imports every ORM model module so Base.metadata knows all tables.
Used by Alembic and the test suite; add new modules here."""

import app.cricket.models  # noqa: F401
import app.football.models  # noqa: F401
import app.live.models  # noqa: F401
import app.shared.models  # noqa: F401
