from alembic import context
from app.config import DATABASE_URL

if context.is_offline_mode():
    context.configure(url=DATABASE_URL, literal_binds=True,
                      dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()
else:
    from app.db import Base, engine

    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
