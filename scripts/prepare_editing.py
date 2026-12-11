"""Create the editing migration against an isolated test schema."""

import os
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

if list(Path("services/api/alembic/versions").glob("0003_editing_*.py")):
    raise SystemExit("Editing migration already exists; refusing to regenerate it")
load_dotenv()
url = make_url(os.environ["TEST_DATABASE_URL"])
assert url.database.endswith("_test") and not url.query.get("options")
schema = "crl_migration_" + uuid4().hex
engine = create_engine(url)
with engine.begin() as connection:
    connection.execute(text(f'CREATE SCHEMA "{schema}"'))
try:
    os.environ["DATABASE_URL"] = url.update_query_dict(
        {"options": f"-csearch_path={schema}"}
    ).render_as_string(hide_password=False)
    config = Config("services/api/alembic.ini")
    command.upgrade(config, "head")
    command.revision(
        config,
        autogenerate=True,
        rev_id="0003_editing",
        message="versioned editing and approval gates",
    )
finally:
    with engine.begin() as connection:
        connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    engine.dispose()
