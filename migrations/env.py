from alembic import context

from app.db import Base, engine

with engine.connect() as connection:
    # SQLite cannot alter most columns in place, so batch mode rebuilds the table.
    context.configure(
        connection=connection, target_metadata=Base.metadata, render_as_batch=True
    )
    with context.begin_transaction():
        context.run_migrations()
