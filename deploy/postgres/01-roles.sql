-- Runs once on an empty volume, connected to POSTGRES_DB.
\set ON_ERROR_STOP on
\set owner_password `cat /run/secrets/owner_password`
\set runtime_password `cat /run/secrets/runtime_password`
BEGIN;
SET LOCAL log_statement = 'none';
SET LOCAL log_min_error_statement = 'panic';
SET LOCAL password_encryption = 'scram-sha-256';
CREATE ROLE dispatch_owner LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD :'owner_password';
CREATE ROLE dispatch_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD :'runtime_password';
ALTER DATABASE dispatch_ai OWNER TO dispatch_owner;
REVOKE ALL ON DATABASE dispatch_ai FROM PUBLIC;
GRANT CONNECT ON DATABASE dispatch_ai TO dispatch_app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
COMMIT;
