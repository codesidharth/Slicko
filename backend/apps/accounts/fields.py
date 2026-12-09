from django.db import models


class CIEmailField(models.EmailField):
    """Email stored as PostgreSQL CITEXT (case-insensitive), as in slicko_schema.sql.

    Django 6.1 removed its built-in CIEmailField, so we define a minimal one.
    Needs the citext extension (created in the first migration).
    """

    def db_type(self, connection):
        return "citext"
