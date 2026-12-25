# Changing the database

Alembic keeps the database in step with `app/models.py`. Run these from `backend/`.

```bash
# 1. Change app/models.py, then write a migration for the difference
poetry run alembic revision --autogenerate -m "Add user phone number"

# 2. Read the new file in alembic/versions/ and correct it

# 3. Apply it, then check that nothing is left over
poetry run alembic upgrade head
poetry run alembic check
```

`alembic downgrade -1` undoes the last migration, `alembic current` shows where the database is, and
`alembic history` lists them all.

## Watch out for

- **A new required column** fails on a table that has rows. Give it a `server_default`, or fill it in
  before making it required.
- **A renamed column** looks like one removed and one added, which loses the data. Use
  `op.alter_column(..., new_column_name=...)`.
- **An applied migration** must not be edited. Write another one.
- **Production:** make a backup first. The Docker image runs `alembic upgrade head` when it starts.
- **SQLite** can't run the migrations. Use PostgreSQL.
