# Postgres 16 with PostGIS (base image) and pgvector (from the PGDG apt repo
# that the base image already has configured).
FROM postgis/postgis:16-3.5

RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-16-pgvector \
    && rm -rf /var/lib/apt/lists/*
