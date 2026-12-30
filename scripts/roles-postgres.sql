-- Least privilege: migrate as the owner, run the app as this role (no DDL).
-- psql -v password=... -v db=... -f scripts/roles-postgres.sql   (as the owner)
CREATE ROLE app LOGIN PASSWORD :'password';
GRANT CONNECT ON DATABASE :"db" TO app;
GRANT USAGE ON SCHEMA public TO app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE ON SEQUENCES TO app;
