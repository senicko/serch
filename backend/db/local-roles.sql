-- Local development and CI only. Postgres runs this once, when its volume is created.

-- CREATEDB lets the tests recreate serch_test. Production does not need it.
CREATE ROLE serch_owner LOGIN CREATEDB PASSWORD 'serch';
CREATE ROLE serch_app LOGIN PASSWORD 'serch';

ALTER DATABASE serch OWNER TO serch_owner;
