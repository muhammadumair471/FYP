FROM postgres:17-bookworm
COPY 01-roles.sql /docker-entrypoint-initdb.d/01-roles.sql
HEALTHCHECK --interval=5s --timeout=4s --start-period=15s --retries=12 CMD ["pg_isready", "-h", "127.0.0.1", "-U", "postgres", "-d", "dispatch_ai"]
