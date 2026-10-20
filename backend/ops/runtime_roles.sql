-- Run once as the database owner, in one transaction, after reviewing the target.
-- No passwords, schema migrations, ownership changes or future-object grants.
-- Roles cannot log in until the operator sets independent generated credentials.
CREATE ROLE cravewise_api NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT NOREPLICATION NOBYPASSRLS;
CREATE ROLE cravewise_price_sync NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT NOREPLICATION NOBYPASSRLS;

GRANT CONNECT ON DATABASE neondb TO cravewise_api, cravewise_price_sync;
GRANT USAGE ON SCHEMA public TO cravewise_api, cravewise_price_sync;

GRANT SELECT ON ingredients, ingredient_prices, recipes, recipe_ingredients,
    recipe_tags, imported_recipes, price_observations, daily_price_references
    TO cravewise_api, cravewise_price_sync;

GRANT SELECT ON customers, customer_sessions, customer_preferences TO cravewise_api;
GRANT INSERT (name, email, password_hash) ON customers TO cravewise_api;
-- Profile edits, password rehash and row-locking require UPDATE; email/id stay immutable.
GRANT UPDATE (name, password_hash, updated_at) ON customers TO cravewise_api;
GRANT USAGE ON SEQUENCE customers_id_seq TO cravewise_api;
GRANT INSERT, DELETE ON customer_sessions TO cravewise_api;
GRANT UPDATE (access_token_hash, refresh_token_hash, access_expires_at)
    ON customer_sessions TO cravewise_api;
GRANT INSERT ON customer_preferences TO cravewise_api;
GRANT UPDATE (pantry, budget, restrictions) ON customer_preferences TO cravewise_api;

GRANT SELECT, INSERT ON price_source_rows TO cravewise_price_sync;
GRANT INSERT ON price_observations, ingredient_prices, daily_price_references
    TO cravewise_price_sync;
GRANT UPDATE (is_current) ON daily_price_references TO cravewise_price_sync;
GRANT USAGE ON SEQUENCE price_source_rows_id_seq, price_observations_id_seq,
    ingredient_prices_id_seq, daily_price_references_id_seq TO cravewise_price_sync;
