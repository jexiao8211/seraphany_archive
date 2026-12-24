"""Check the connection to the database in .env.production and list its tables.

Usage, from the backend directory: poetry run python check_production_db.py

Not named test_*: pytest would import it and connect to production.
"""

import sys

from dotenv import dotenv_values
from sqlalchemy import create_engine, inspect

url = dotenv_values(".env.production").get("DATABASE_URL")
if not url:
    sys.exit("DATABASE_URL not found in .env.production")

engine = create_engine(url)
print(f"Connecting to {engine.url.host}...")
tables = inspect(engine).get_table_names()
print(f"Connected. Tables: {', '.join(tables) or 'none, run the migrations'}")
