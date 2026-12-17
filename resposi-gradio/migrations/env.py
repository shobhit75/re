from alembic import context

from insurecore.db import models  # noqa: F401  (registers tables)
from insurecore.db.base import Base, engine

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
