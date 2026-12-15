-- Profile: display name, avatar seed, optional email, time of the last password change.
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS display_name  text CHECK (display_name IS NULL OR char_length(display_name) BETWEEN 1 AND 40),
    ADD COLUMN IF NOT EXISTS email         text CHECK (email IS NULL OR char_length(email) BETWEEN 3 AND 254),
    ADD COLUMN IF NOT EXISTS avatar_seed   integer NOT NULL DEFAULT floor(random() * 2147483647)::integer,
    ADD COLUMN IF NOT EXISTS pw_changed_at timestamptz;

-- A deleted account keeps none of the profile data, whichever path deletes it.
CREATE OR REPLACE FUNCTION users_scrub_profile() RETURNS trigger AS $$
BEGIN
    IF NEW.deleted_at IS NOT NULL THEN
        NEW.display_name := NULL;
        NEW.email := NULL;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS users_scrub_profile ON users;
CREATE TRIGGER users_scrub_profile BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION users_scrub_profile();

-- The app role cannot UPDATE users. It calls these functions, each of which touches one person only.
CREATE OR REPLACE FUNCTION set_display_name(uid bigint, new_name text) RETURNS boolean AS $$
DECLARE n text := nullif(btrim(new_name), '');
BEGIN
    IF n IS NOT NULL AND char_length(n) > 40 THEN RETURN false; END IF;
    UPDATE users SET display_name = n WHERE id = uid AND deleted_at IS NULL;
    RETURN FOUND;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public;

CREATE OR REPLACE FUNCTION reroll_avatar(uid bigint) RETURNS integer AS $$
DECLARE s integer;
BEGIN
    UPDATE users SET avatar_seed = floor(random() * 2147483647)::integer
    WHERE id = uid AND deleted_at IS NULL RETURNING avatar_seed INTO s;
    RETURN s;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public;

CREATE OR REPLACE FUNCTION set_email(uid bigint, new_mail text) RETURNS boolean AS $$
DECLARE m text := nullif(lower(btrim(new_mail)), '');
BEGIN
    IF m IS NOT NULL AND (char_length(m) > 254 OR m !~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$') THEN
        RETURN false;
    END IF;
    UPDATE users SET email = m WHERE id = uid AND deleted_at IS NULL;
    RETURN FOUND;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public;

CREATE OR REPLACE FUNCTION change_password(uid bigint, new_hash text) RETURNS boolean AS $$
BEGIN
    IF new_hash IS NULL OR new_hash NOT LIKE '$argon2%' THEN RETURN false; END IF;
    UPDATE users SET password_hash = new_hash, pw_changed_at = date_trunc('second', now())
    WHERE id = uid AND deleted_at IS NULL;
    RETURN FOUND;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public;

REVOKE EXECUTE ON FUNCTION set_display_name(bigint, text), reroll_avatar(bigint),
    set_email(bigint, text), change_password(bigint, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION set_display_name(bigint, text), reroll_avatar(bigint),
    set_email(bigint, text), change_password(bigint, text) TO dp_app;
