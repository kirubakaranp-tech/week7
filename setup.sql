DROP DATABASE IF EXISTS week7;
DROP ROLE IF EXISTS app_user;
CREATE ROLE app_user LOGIN PASSWORD 'app_password';
CREATE DATABASE week7;
\c week7

CREATE TABLE tenants (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE users (username TEXT PRIMARY KEY, password_hash TEXT, role TEXT, tenant_id INTEGER REFERENCES tenants(id));
CREATE TABLE documents (id INTEGER PRIMARY KEY, tenant_id INTEGER REFERENCES tenants(id), title TEXT, content TEXT);
CREATE TABLE chats (id SERIAL PRIMARY KEY, tenant_id INTEGER REFERENCES tenants(id), username TEXT, message TEXT);

GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA public TO app_user;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO app_user;

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON documents USING (tenant_id = current_setting('app.tenant_id')::int);
