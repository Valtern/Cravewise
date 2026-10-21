-- Owner-run AFTER migration 0008; never API startup or Railway predeploy.
-- Existing restricted roles must already exist (runtime_roles.sql).
BEGIN;
GRANT SELECT, INSERT ON auth_email_gate TO cravewise_api;
GRANT UPDATE (id) ON auth_email_gate TO cravewise_api; -- SELECT FOR UPDATE
GRANT SELECT, INSERT, UPDATE, DELETE ON
    auth_email_challenges, auth_abuse, auth_verified_emails,
    auth_session_lifetimes, auth_spent_refresh, auth_device_credentials TO cravewise_api;
GRANT UPDATE (expires_at) ON customer_sessions TO cravewise_api;
-- The price job receives no new access. No DDL/ownership/schema grants.
COMMIT;
