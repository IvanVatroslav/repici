from django.db import migrations

# A dismissed match candidate is permanent. The model enforces this in
# MatchCandidate.save(); this trigger also covers queryset.update() and SQL.
FORWARD = """
CREATE OR REPLACE FUNCTION reports_match_dismissal_is_final() RETURNS trigger AS $$
BEGIN
    IF OLD.status = 'dismissed' AND NEW.status <> 'dismissed' THEN
        RAISE EXCEPTION 'Dismissed match candidates cannot be reopened (id %)', OLD.id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER reports_match_dismissal_is_final
    BEFORE UPDATE OF status ON reports_matchcandidate
    FOR EACH ROW EXECUTE FUNCTION reports_match_dismissal_is_final();
"""

REVERSE = """
DROP TRIGGER IF EXISTS reports_match_dismissal_is_final ON reports_matchcandidate;
DROP FUNCTION IF EXISTS reports_match_dismissal_is_final();
"""


class Migration(migrations.Migration):
    dependencies = [("reports", "0001_initial")]

    operations = [migrations.RunSQL(FORWARD, REVERSE)]
