#!/bin/sh

# exit immediately if a command exits with a non-zero status
set -e

echo "Starting bootstrapping procedure..."

# Resolve variables with defaults in case they're omitted
DB_HOST=${POSTGRES_SERVER:-"postgres"}
DB_PORT=${POSTGRES_PORT:-5432}

# Wait for PostgreSQL container port to become reachable
echo "Waiting for PostgreSQL database at $DB_HOST:$DB_PORT..."
until nc -z -v -w30 "$DB_HOST" "$DB_PORT"
do
  echo "Database is unavailable - sleeping..."
  sleep 1
done
echo "PostgreSQL database is online and reachable!"

# Guarantee versions migration folder exists
mkdir -p migrations/versions

# Check if we need to create the initial Alembic migration
# If the versions folder contains no python files, generate an initial migration
if [ -z "$(find migrations/versions -name "*.py")" ]; then
  echo "No existing Alembic migration versions detected. Autogenerating initial migration..."
  alembic revision --autogenerate -m "Initial migration"
else
  echo "Existing migration scripts discovered. Skipping autogeneration."
fi

# Apply migrations to bring the database schema up to date
echo "Applying database schema migrations..."
alembic upgrade head
echo "Database migrations completed successfully!"

# Launch the FastAPI app via Uvicorn with hot reload enabled for development
echo "Launching FastAPI application server via Uvicorn..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
