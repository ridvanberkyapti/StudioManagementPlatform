-- Prevent writes between the preflight and installation of the guards.
LOCK TABLE opportunities, memberships, users IN SHARE ROW EXCLUSIVE MODE;

CREATE FUNCTION crm_requires_owner(stage text, previous text) RETURNS boolean
LANGUAGE sql IMMUTABLE AS $$
    SELECT (CASE WHEN stage='paused' THEN previous ELSE stage END)
           IN ('contacted','materials_sent','meeting','proposal');
$$;

DO $$
BEGIN
    IF EXISTS (SELECT FROM opportunities o WHERE crm_requires_owner(o.stage,o.previous_stage)
        AND NOT EXISTS (SELECT FROM memberships m JOIN users u ON u.id=m.user_id
            WHERE m.id=o.owner_member_id AND m.organization_id=o.organization_id AND m.active
              AND u.is_active AND m.role IN ('admin','sales'))) THEN
        RAISE EXCEPTION 'Migration öncesi açık fırsatlara etkin bir satış sorumlusu atayın.' USING ERRCODE='23514';
    END IF;
END $$;

CREATE FUNCTION crm_validate_owner() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE assigned boolean;
BEGIN
    assigned := NEW.owner_member_id IS NOT NULL;
    IF TG_OP='UPDATE' THEN
        IF (OLD.stage IN ('won','lost') OR NEW.stage IN ('won','lost'))
           AND NEW.owner_member_id IS DISTINCT FROM OLD.owner_member_id THEN
            RAISE EXCEPTION 'Kapanışta ve kapanmış fırsatta sorumlu değiştirilemez.' USING ERRCODE='23514';
        END IF;
        assigned := NEW.owner_member_id IS DISTINCT FROM OLD.owner_member_id AND NEW.owner_member_id IS NOT NULL;
    END IF;
    IF assigned OR crm_requires_owner(NEW.stage,NEW.previous_stage) THEN
        PERFORM m.id FROM memberships m JOIN users u ON u.id=m.user_id
            WHERE m.id=NEW.owner_member_id AND m.organization_id=NEW.organization_id
              AND m.active AND u.is_active AND m.role IN ('admin','sales') FOR SHARE OF m,u;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Bu aşama için etkin bir satış sorumlusu atayın.' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;

-- Alphabetically follows crm_guard, which derives previous_stage.
CREATE TRIGGER crm_owner_rule BEFORE INSERT OR UPDATE ON opportunities
    FOR EACH ROW EXECUTE FUNCTION crm_validate_owner();

CREATE FUNCTION crm_keep_active_owner() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME='users' THEN
        IF OLD.is_active AND NOT NEW.is_active AND EXISTS (
            SELECT FROM opportunities o JOIN memberships m ON m.id=o.owner_member_id
            WHERE m.user_id=OLD.id AND crm_requires_owner(o.stage,o.previous_stage)) THEN
            RAISE EXCEPTION 'Önce açık fırsatları başka bir sorumluya atayın.' USING ERRCODE='23514';
        END IF;
    ELSE
        IF EXISTS (SELECT FROM opportunities o WHERE o.owner_member_id=OLD.id
                   AND crm_requires_owner(o.stage,o.previous_stage)) THEN
            PERFORM id FROM users WHERE id=NEW.user_id AND is_active FOR SHARE;
            IF NOT FOUND OR NOT NEW.active OR NEW.role NOT IN ('admin','sales') THEN
                RAISE EXCEPTION 'Önce açık fırsatları başka bir sorumluya atayın.' USING ERRCODE='23514';
            END IF;
        END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER crm_member_owner BEFORE UPDATE OF active,role,user_id ON memberships
    FOR EACH ROW EXECUTE FUNCTION crm_keep_active_owner();
CREATE TRIGGER crm_user_owner BEFORE UPDATE OF is_active ON users
    FOR EACH ROW EXECUTE FUNCTION crm_keep_active_owner();
