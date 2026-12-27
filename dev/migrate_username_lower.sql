-- Usernames are unique ignoring case, so Admin and admin cannot both exist.
-- Fails, and changes nothing, if two existing usernames differ only in case.
CREATE UNIQUE INDEX IF NOT EXISTS users_username_lower_key ON users (lower(username));
