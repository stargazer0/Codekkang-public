-- The provisioner starts a transaction before loading the project seed.
INSERT INTO users (username, password_hash)
VALUES ('demo', @demo_password_hash)
ON DUPLICATE KEY UPDATE username = VALUES(username);

INSERT INTO assignments (user_id, project_slug, version)
SELECT id, 'lunch-total', 1 FROM users WHERE username = 'demo'
ON DUPLICATE KEY UPDATE user_id = VALUES(user_id);

-- Record v2 together with the seed. Disconnect rolls back an unfinished transaction.
INSERT INTO schema_migrations (version) VALUES (2)
ON DUPLICATE KEY UPDATE version = VALUES(version);
-- The provisioner commits the legacy seed and catalog together.
