from logging.config import fileConfig

from alembic import context
import sqlalchemy as sa
from sqlalchemy import engine_from_config, inspect, pool, text

from app.core.config import get_settings
from app.db.base import Base
import app.models  # noqa: F401  # Ensure all ORM models are registered on Base.metadata

VERSION_NUM_SIZE = 128

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL.replace("%", "%%"))

target_metadata = Base.metadata


def _ensure_version_num_size(
    connection: sa.Connection | None = None,
    size: int = VERSION_NUM_SIZE,
) -> None:
    """Ensure Alembic's version_num column supports revision IDs up to `size` chars.

    Alembic 1.14 accepts `version_num_size` in `context.configure()` opts but still
    defaults `alembic_version.version_num` to `String(32)`. Updating the configured
    version table definition and widening an existing PostgreSQL `alembic_version`
    column preserves existing data and migration history without resetting the DB.
    """
    migration_context = context.get_context()
    version_col = migration_context._version.c.version_num
    current_length = getattr(version_col.type, "length", None)
    if current_length is None or current_length < size:
        version_col.type = sa.String(size)

    if connection is not None and connection.dialect.name == "postgresql":
        schema = migration_context.version_table_schema
        table_name = migration_context.version_table
        inspector = inspect(connection)
        if inspector.has_table(table_name, schema=schema):
            for col in inspector.get_columns(table_name, schema=schema):
                if col["name"] == "version_num":
                    existing_length = getattr(col["type"], "length", None)
                    if existing_length is not None and existing_length < size:
                        preparer = migration_context.dialect.identifier_preparer
                        quoted_table = (
                            f"{preparer.quote(schema)}.{preparer.quote(table_name)}"
                            if schema
                            else preparer.quote(table_name)
                        )
                        connection.execute(
                            text(
                                f"ALTER TABLE {quoted_table} "
                                f"ALTER COLUMN version_num TYPE VARCHAR({int(size)})"
                            )
                        )
                    break


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        version_num_size=VERSION_NUM_SIZE,
    )
    _ensure_version_num_size()

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            version_num_size=VERSION_NUM_SIZE,
        )

        with context.begin_transaction():
            _ensure_version_num_size(connection=connection)
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
