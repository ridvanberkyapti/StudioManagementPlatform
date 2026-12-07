CREATE FUNCTION rd_project_assignee(member uuid,project uuid) RETURNS boolean LANGUAGE sql STABLE AS $$
 SELECT member IS NULL OR EXISTS (SELECT FROM memberships m JOIN projects p ON p.organization_id=m.organization_id
 JOIN users u ON u.id=m.user_id WHERE p.id=project AND m.id=member AND m.active AND u.is_active AND (
 m.role='admin' OR (m.role='project_manager' AND p.manager_member_id=member)
 OR (m.role='member' AND EXISTS (SELECT FROM project_members pm WHERE pm.project_id=p.id AND pm.member_id=m.id AND pm.project_role='member'))));
$$;

CREATE FUNCTION rd_owner() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE project uuid;
BEGIN
    IF TG_TABLE_NAME='release_checks' THEN
        SELECT project_id INTO project FROM releases WHERE id=NEW.release_id;
    ELSE
        project:=NEW.project_id;
    END IF;
    IF NOT rd_project_assignee(NEW.owner_member_id,project) THEN
        RAISE EXCEPTION 'Sorumlu kişi etkin proje ekibinde olmalıdır.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER rd_owner BEFORE INSERT OR UPDATE OF owner_member_id ON bugs FOR EACH ROW EXECUTE FUNCTION rd_owner();
CREATE TRIGGER rd_owner BEFORE INSERT OR UPDATE OF owner_member_id ON release_checks FOR EACH ROW EXECUTE FUNCTION rd_owner();

CREATE TRIGGER rd_keep_history BEFORE TRUNCATE ON builds FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();
CREATE TRIGGER rd_keep_history BEFORE TRUNCATE ON releases FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();
CREATE TRIGGER rd_keep_history BEFORE TRUNCATE ON release_checks FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();
CREATE TRIGGER rd_keep_history BEFORE TRUNCATE ON test_sessions FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();
CREATE TRIGGER rd_keep_history BEFORE TRUNCATE ON test_participants FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();
CREATE TRIGGER rd_keep_history BEFORE TRUNCATE ON questions FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();
CREATE TRIGGER rd_keep_history BEFORE TRUNCATE ON responses FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();
CREATE TRIGGER rd_keep_history BEFORE TRUNCATE ON bugs FOR EACH STATEMENT EXECUTE FUNCTION cc_reject_truncate();
