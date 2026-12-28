-- A withdrawn need no longer shows its "approved and is now on the public board" notice as unread.
-- Replaces notify_need(); the trigger needs_notify and the grants stay as they are. Safe to run twice.
CREATE OR REPLACE FUNCTION notify_need() RETURNS trigger AS $$
BEGIN
    IF OLD.status = 'pending' AND NEW.status = 'published' THEN
        PERFORM add_notification(NEW.requester_id, 'Your request #' || NEW.id || ' was approved and is now on the public board.', '/needs/mine');
    ELSIF OLD.status = 'pending' AND NEW.status = 'rejected' THEN
        PERFORM add_notification(NEW.requester_id, 'Your request #' || NEW.id || ' was not approved. Open your page to see the reason from the verifier.', '/needs/mine');
    ELSIF OLD.status = 'published' AND NEW.status = 'fulfilled' THEN
        PERFORM add_notification(NEW.requester_id, 'Your request #' || NEW.id || ' is fully covered.', '/needs/mine');
    ELSIF NEW.status = 'withdrawn' THEN
        -- the approval notice is not current any more once the need is off the board: mark it read, keep it in the history
        UPDATE notifications SET read_at = now()
         WHERE read_at IS NULL AND user_id = NEW.requester_id
           AND message = 'Your request #' || NEW.id || ' was approved and is now on the public board.';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public;
