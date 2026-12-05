-- Runs once when the Postgres volume is first initialized.
-- A separate database for the automated test-suite so tests never touch development data.
CREATE DATABASE algolab_test OWNER algolab;
