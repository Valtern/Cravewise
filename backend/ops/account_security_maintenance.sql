-- Optional owner-scheduled daily maintenance, using cravewise_api (never the price role).
-- Run only AFTER migration 0008 and its grants. No schema changes or catalog writes.
BEGIN;
DELETE FROM customer_sessions WHERE expires_at <= CURRENT_TIMESTAMP;
DELETE FROM auth_device_credentials WHERE expires_at <= CURRENT_TIMESTAMP;
UPDATE auth_email_challenges SET password_hash = NULL
WHERE expires_at <= CURRENT_TIMESTAMP AND password_hash IS NOT NULL;
DELETE FROM auth_email_challenges WHERE created_at < CURRENT_TIMESTAMP - INTERVAL '2 days';
DELETE FROM auth_abuse WHERE updated_at < CURRENT_TIMESTAMP - INTERVAL '2 days';
COMMIT;
