"""Run Alembic migrations against the database in .env.production.

Usage, from the backend directory: poetry run python run_production_migrations.py
"""

import os
import sys

from alembic.config import Config
from dotenv import dotenv_values

from alembic import command

url = dotenv_values(".env.production").get("DATABASE_URL")
if not url:
    sys.exit("DATABASE_URL not found in .env.production")

os.environ["DATABASE_URL"] = url  # read by alembic/env.py
command.upgrade(Config("alembic.ini"), "head")
print("All migrations applied.")
