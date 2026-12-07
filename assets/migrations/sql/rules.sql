ALTER TABLE asset_versions ADD CONSTRAINT a_asset_versions_asset_fk FOREIGN KEY (organization_id,asset_id) REFERENCES assets (organization_id,id);

ALTER TABLE asset_versions ADD CONSTRAINT a_asset_versions_file_fk FOREIGN KEY (organization_id,file_id) REFERENCES files (organization_id,id);

ALTER TABLE asset_versions ADD CONSTRAINT a_asset_versions_author_member_fk FOREIGN KEY (organization_id,author_member_id) REFERENCES memberships (organization_id,id);

ALTER TABLE asset_licenses ADD CONSTRAINT a_asset_licenses_asset_version_fk FOREIGN KEY (organization_id,asset_version_id) REFERENCES asset_versions (organization_id,id);

ALTER TABLE asset_licenses ADD CONSTRAINT a_asset_licenses_owner_party_fk FOREIGN KEY (organization_id,owner_party_id) REFERENCES parties (organization_id,id);

ALTER TABLE asset_licenses ADD CONSTRAINT a_asset_licenses_license_file_fk FOREIGN KEY (organization_id,license_file_id) REFERENCES files (organization_id,id);

ALTER TABLE asset_licenses ADD CONSTRAINT a_asset_licenses_client_permission_file_fk FOREIGN KEY (organization_id,client_permission_file_id) REFERENCES files (organization_id,id);

ALTER TABLE asset_licenses ADD CONSTRAINT a_asset_licenses_reviewed_by_fk FOREIGN KEY (organization_id,reviewed_by_id) REFERENCES memberships (organization_id,id);

ALTER TABLE project_assets ADD CONSTRAINT a_project_assets_project_fk FOREIGN KEY (organization_id,project_id) REFERENCES projects (organization_id,id);

ALTER TABLE project_assets ADD CONSTRAINT a_project_assets_asset_version_fk FOREIGN KEY (organization_id,asset_version_id) REFERENCES asset_versions (organization_id,id);

ALTER TABLE project_assets ADD CONSTRAINT a_project_assets_checked_by_fk FOREIGN KEY (organization_id,checked_by_id) REFERENCES memberships (organization_id,id);

ALTER TABLE asset_tags ADD CONSTRAINT a_asset_tags_asset_fk FOREIGN KEY (organization_id,asset_id) REFERENCES assets (organization_id,id);

ALTER TABLE asset_tags ADD CONSTRAINT a_asset_tags_tag_fk FOREIGN KEY (organization_id,tag_id) REFERENCES tags (organization_id,id);

ALTER TABLE assets ADD CONSTRAINT asset_values_ck CHECK (name ~ '[^[:space:]]' AND category IN ('model','animation','audio','image','code','other') AND visibility IN ('internal','client'));

ALTER TABLE asset_versions ADD CONSTRAINT asset_label_ck CHECK (version_label ~ '[^[:space:]]');

ALTER TABLE asset_licenses ADD CONSTRAINT asset_license_values_ck CHECK (reuse_status IN ('allowed','restricted','unknown') AND (reviewed_at IS NULL) = (reviewed_by_id IS NULL) AND (source_url='' OR source_url ~ '^https?://[^/@?#[:space:]]+(/[^?#[:space:]]*)?$'));

ALTER TABLE project_assets ADD CONSTRAINT asset_purpose_ck CHECK (purpose ~ '[^[:space:]]');

CREATE FUNCTION asset_tag_key(input text) RETURNS text LANGUAGE plpgsql IMMUTABLE STRICT AS $$
BEGIN
    RETURN lower(normalize(regexp_replace(input, '^[[:space:]]+|[[:space:]]+$', '', 'g'), NFC) COLLATE "und-x-icu");
END;
$$;

CREATE FUNCTION asset_tag_normalize() RETURNS trigger LANGUAGE plpgsql  AS $$
BEGIN
    NEW.normalized_name := asset_tag_key(NEW.name);
    IF NEW.normalized_name='' THEN RAISE EXCEPTION 'Etiket adı boş.' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER asset_tag_normalize BEFORE INSERT OR UPDATE ON tags  FOR EACH ROW EXECUTE FUNCTION asset_tag_normalize();

CREATE FUNCTION asset_history_guard() RETURNS trigger LANGUAGE plpgsql  AS $$
BEGIN
    RAISE EXCEPTION 'Tarihsel kayıt değiştirilemez.' USING ERRCODE='23514';
END;
$$;

CREATE TRIGGER asset_history_guard BEFORE UPDATE OR DELETE ON asset_versions  FOR EACH ROW EXECUTE FUNCTION asset_history_guard();

CREATE TRIGGER asset_history_guard BEFORE UPDATE OR DELETE ON project_assets  FOR EACH ROW EXECUTE FUNCTION asset_history_guard();

CREATE FUNCTION asset_version_snapshot() RETURNS trigger LANGUAGE plpgsql  AS $$
DECLARE f files%ROWTYPE;
BEGIN
    PERFORM 1 FROM assets WHERE id=NEW.asset_id AND archived_at IS NULL FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Etkin varlık gerekli.' USING ERRCODE='23514'; END IF;
    SELECT * INTO STRICT f FROM files WHERE id=NEW.file_id AND archived_at IS NULL FOR SHARE;
    IF coalesce(f.version_ref,'') !~ '[^[:space:]]' OR f.external_url ~ '[?#]' THEN RAISE EXCEPTION 'Kalıcı dosya adresi gerekli.' USING ERRCODE='23514'; END IF;
    NEW.file_snapshot := jsonb_build_object('name',f.name,'url',f.external_url,'version_ref',f.version_ref);
    RETURN NEW;
END;
$$;

CREATE TRIGGER asset_version_snapshot BEFORE INSERT ON asset_versions  FOR EACH ROW EXECUTE FUNCTION asset_version_snapshot();

CREATE FUNCTION asset_license_required() RETURNS trigger LANGUAGE plpgsql  AS $$
DECLARE version_id uuid;
BEGIN
    IF TG_TABLE_NAME='asset_versions' THEN version_id:=NEW.id; ELSE version_id:=OLD.asset_version_id; END IF;
    IF EXISTS (SELECT FROM asset_versions WHERE id=version_id)
       AND NOT EXISTS (SELECT FROM asset_licenses WHERE asset_version_id=version_id) THEN
        RAISE EXCEPTION 'Her sürüm için lisans gerekli.' USING ERRCODE='23514';
    END IF;
    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER asset_license_required AFTER INSERT ON asset_versions DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION asset_license_required();

CREATE CONSTRAINT TRIGGER asset_license_required AFTER DELETE OR UPDATE ON asset_licenses DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION asset_license_required();

CREATE FUNCTION asset_license_check() RETURNS trigger LANGUAGE plpgsql  AS $$
DECLARE owner_kind text;
BEGIN
    IF TG_OP='UPDATE' AND (OLD.asset_version_id,OLD.organization_id,OLD.id) IS DISTINCT FROM
       (NEW.asset_version_id,NEW.organization_id,NEW.id) THEN
        RAISE EXCEPTION 'Lisans kimliği değiştirilemez.' USING ERRCODE='23514';
    END IF;
    SELECT kind INTO owner_kind FROM parties WHERE id=NEW.owner_party_id FOR SHARE;
    IF owner_kind='client' AND NEW.reuse_status='allowed' AND NEW.client_permission_file_id IS NULL
       AND NEW.client_permission_note !~ '[^[:space:]]' THEN
        RAISE EXCEPTION 'Müşteri izni gerekli.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER asset_license_check BEFORE INSERT OR UPDATE ON asset_licenses  FOR EACH ROW EXECUTE FUNCTION asset_license_check();

CREATE FUNCTION asset_owner_kind_check() RETURNS trigger LANGUAGE plpgsql  AS $$
BEGIN
    IF NEW.kind='client' AND OLD.kind<>NEW.kind AND EXISTS
       (SELECT FROM asset_licenses WHERE owner_party_id=NEW.id AND reuse_status='allowed'
        AND client_permission_file_id IS NULL AND client_permission_note !~ '[^[:space:]]') THEN
        RAISE EXCEPTION 'Mevcut lisans için müşteri izni gerekli.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER asset_owner_kind_check BEFORE UPDATE OF kind ON parties  FOR EACH ROW EXECUTE FUNCTION asset_owner_kind_check();

CREATE FUNCTION asset_check_link() RETURNS trigger LANGUAGE plpgsql  AS $$
BEGIN
    SELECT l.reuse_status INTO STRICT NEW.status_at_check FROM asset_licenses l
      JOIN asset_versions v ON v.id=l.asset_version_id JOIN assets a ON a.id=v.asset_id
      WHERE v.id=NEW.asset_version_id AND a.archived_at IS NULL FOR SHARE OF l,a;
    IF NOT EXISTS (SELECT FROM memberships m JOIN projects p ON p.id=NEW.project_id
        JOIN users u ON u.id=m.user_id WHERE m.id=NEW.checked_by_id AND m.active AND u.is_active
        AND p.state<>'archived' AND (m.role='admin' OR (m.role='project_manager' AND p.manager_member_id=m.id))) THEN
        RAISE EXCEPTION 'Yetkili proje yöneticisi gerekli.' USING ERRCODE='23514';
    END IF;
    IF NEW.status_at_check<>'allowed' AND NEW.exception_reason !~ '[^[:space:]]' THEN
        RAISE EXCEPTION 'Kullanım istisnası için gerekçe gerekli.' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER asset_check_link BEFORE INSERT ON project_assets  FOR EACH ROW EXECUTE FUNCTION asset_check_link();

-- TRUNCATE bypasses row-level deferred cardinality and append-only guards.
CREATE TRIGGER asset_no_truncate BEFORE TRUNCATE ON asset_licenses
    FOR EACH STATEMENT EXECUTE FUNCTION asset_history_guard();
CREATE TRIGGER asset_no_truncate BEFORE TRUNCATE ON project_assets
    FOR EACH STATEMENT EXECUTE FUNCTION asset_history_guard();
CREATE TRIGGER asset_no_truncate BEFORE TRUNCATE ON asset_versions
    FOR EACH STATEMENT EXECUTE FUNCTION asset_history_guard();