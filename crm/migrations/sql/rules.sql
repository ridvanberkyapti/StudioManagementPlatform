ALTER TABLE opportunities ADD CONSTRAINT c_opportunities_project_fk FOREIGN KEY (organization_id,project_id) REFERENCES projects (organization_id,id);

ALTER TABLE opportunities ADD CONSTRAINT c_opportunities_party_fk FOREIGN KEY (organization_id,party_id) REFERENCES parties (organization_id,id);

ALTER TABLE opportunities ADD CONSTRAINT c_opportunities_contact_fk FOREIGN KEY (organization_id,contact_id) REFERENCES contacts (organization_id,id);

ALTER TABLE opportunities ADD CONSTRAINT c_opportunities_owner_member_fk FOREIGN KEY (organization_id,owner_member_id) REFERENCES memberships (organization_id,id);

ALTER TABLE opportunities ADD CONSTRAINT c_opportunities_converted_project_fk FOREIGN KEY (organization_id,converted_project_id) REFERENCES projects (organization_id,id);

ALTER TABLE activities ADD CONSTRAINT c_activities_opportunity_fk FOREIGN KEY (organization_id,opportunity_id) REFERENCES opportunities (organization_id,id);

ALTER TABLE activities ADD CONSTRAINT c_activities_contact_fk FOREIGN KEY (organization_id,contact_id) REFERENCES contacts (organization_id,id);

ALTER TABLE opportunity_materials ADD CONSTRAINT c_opportunity_materials_opportunity_fk FOREIGN KEY (organization_id,opportunity_id) REFERENCES opportunities (organization_id,id);

ALTER TABLE opportunity_materials ADD CONSTRAINT c_opportunity_materials_file_fk FOREIGN KEY (organization_id,file_id) REFERENCES files (organization_id,id);

ALTER TABLE opportunity_materials ADD CONSTRAINT c_opportunity_materials_build_fk FOREIGN KEY (organization_id,build_id) REFERENCES builds (organization_id,id);

ALTER TABLE contacts ADD CONSTRAINT crm_contact_party_key UNIQUE (party_id,id);

ALTER TABLE opportunities ADD CONSTRAINT crm_contact_party_fk FOREIGN KEY (party_id,contact_id) REFERENCES contacts(party_id,id);

ALTER TABLE opportunities ADD CONSTRAINT crm_party_opp_key UNIQUE (party_id,id);

ALTER TABLE activities ADD COLUMN party_id uuid NOT NULL;

ALTER TABLE opportunity_materials ADD COLUMN build_project_id uuid;

ALTER TABLE activities ADD CONSTRAINT crm_activity_party_fk FOREIGN KEY (party_id,opportunity_id) REFERENCES opportunities(party_id,id);

ALTER TABLE activities ADD CONSTRAINT crm_activity_contact_fk FOREIGN KEY (party_id,contact_id) REFERENCES contacts(party_id,id);

ALTER TABLE opportunity_materials ADD CONSTRAINT crm_material_project_fk FOREIGN KEY (build_project_id,build_id) REFERENCES builds(project_id,id);

ALTER TABLE opportunities ADD CONSTRAINT crm_opportunity_ck CHECK (type IN ('publisher_deal','codev_sale') AND title ~ '[^[:space:]]' AND
    stage IN ('identified','contacted','materials_sent','meeting','proposal','won','lost','paused')
    AND ((estimated_value_original IS NULL AND currency='') OR (estimated_value_original IS NOT NULL AND estimated_value_original>=0 AND currency ~ '^[A-Z]{3}$'))
    AND (stage<>'lost' OR lost_reason ~ '[^[:space:]]'));

ALTER TABLE activities ADD CONSTRAINT crm_activity_ck CHECK (channel IN ('call','email','meeting','other') AND summary ~ '[^[:space:]]');

ALTER TABLE opportunity_materials ADD CONSTRAINT crm_material_ck CHECK (file_id IS NOT NULL OR build_id IS NOT NULL);

CREATE FUNCTION crm_opportunity_guard() RETURNS trigger LANGUAGE plpgsql  AS $$
DECLARE flow text[] := ARRAY['identified','contacted','materials_sent','meeting','proposal','won'];
BEGIN
    IF TG_OP='INSERT' THEN
        IF NEW.stage<>'identified' OR NEW.converted_project_id IS NOT NULL THEN
            RAISE EXCEPTION 'Fırsat identified aşamasında başlamalı.' USING ERRCODE='23514';
        END IF;
        NEW.previous_stage:='';
    ELSE
        IF (NEW.party_id,NEW.project_id,NEW.organization_id) IS DISTINCT FROM
           (OLD.party_id,OLD.project_id,OLD.organization_id) THEN
            RAISE EXCEPTION 'Fırsatın firma ve oyun bağlamı sabittir.' USING ERRCODE='23514';
        END IF;
        NEW.previous_stage:=OLD.previous_stage;
        IF NEW.stage<>OLD.stage THEN
            IF OLD.stage IN ('won','lost') THEN
                RAISE EXCEPTION 'Son aşama değiştirilemez.' USING ERRCODE='23514';
            ELSIF NEW.stage='lost' THEN NEW.previous_stage:='';
            ELSIF OLD.stage='paused' AND NEW.stage=OLD.previous_stage THEN NEW.previous_stage:='';
            ELSIF NEW.stage='paused' THEN NEW.previous_stage:=OLD.stage;
            ELSIF OLD.stage='paused' OR array_position(flow,NEW.stage) IS DISTINCT FROM array_position(flow,OLD.stage)+1 THEN
                RAISE EXCEPTION 'Geçersiz satış aşaması geçişi.' USING ERRCODE='23514';
            END IF;
        END IF;
        IF OLD.stage='lost' AND OLD.lost_reason<>NEW.lost_reason THEN
            RAISE EXCEPTION 'Kayıp gerekçesi değiştirilemez.' USING ERRCODE='23514';
        END IF;
        IF NEW.converted_project_id IS DISTINCT FROM OLD.converted_project_id THEN
            IF OLD.converted_project_id IS NOT NULL OR OLD.stage<>'won' OR NOT EXISTS (
                SELECT FROM projects p JOIN parties f ON f.id=NEW.party_id
                WHERE p.id=NEW.converted_project_id AND p.state<>'archived' AND
                ((p.kind='client_codev' AND p.client_party_id=f.id AND f.kind='client')
                 OR (p.id=NEW.project_id AND p.kind<>'client_codev' AND f.kind='publisher'))
            ) THEN RAISE EXCEPTION 'Geçersiz proje dönüşümü.' USING ERRCODE='23514'; END IF;
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER crm_guard BEFORE INSERT OR UPDATE ON opportunities  FOR EACH ROW EXECUTE FUNCTION crm_opportunity_guard();

CREATE FUNCTION crm_history_guard() RETURNS trigger LANGUAGE plpgsql  AS $$
BEGIN
    RAISE EXCEPTION 'Gönderim ve görüşme geçmişi değiştirilemez.' USING ERRCODE='23514';
END;
$$;

CREATE TRIGGER crm_history BEFORE UPDATE OR DELETE ON activities  FOR EACH ROW EXECUTE FUNCTION crm_history_guard();

CREATE TRIGGER crm_history BEFORE UPDATE OR DELETE ON opportunity_materials  FOR EACH ROW EXECUTE FUNCTION crm_history_guard();

CREATE FUNCTION crm_activity_context() RETURNS trigger LANGUAGE plpgsql  AS $$
BEGIN
    SELECT party_id INTO STRICT NEW.party_id FROM opportunities WHERE id=NEW.opportunity_id FOR UPDATE;
    RETURN NEW;
END;
$$;

CREATE TRIGGER crm_activity_context BEFORE INSERT ON activities  FOR EACH ROW EXECUTE FUNCTION crm_activity_context();

CREATE FUNCTION crm_followup() RETURNS trigger LANGUAGE plpgsql  AS $$
BEGIN
    IF NEW.id=(SELECT id FROM activities WHERE opportunity_id=NEW.opportunity_id
               ORDER BY occurred_at DESC,id DESC LIMIT 1) THEN
        UPDATE opportunities SET next_followup_on=NEW.followup_on,updated_at=now() WHERE id=NEW.opportunity_id;
    END IF;
    RETURN NULL;
END;
$$;

CREATE TRIGGER crm_followup AFTER INSERT ON activities  FOR EACH ROW EXECUTE FUNCTION crm_followup();

CREATE FUNCTION crm_file_evidence(file_key uuid) RETURNS jsonb LANGUAGE plpgsql  AS $$
DECLARE f files%ROWTYPE;
BEGIN
    SELECT * INTO STRICT f FROM files WHERE id=file_key AND archived_at IS NULL FOR SHARE;
    IF coalesce(f.version_ref,'') !~ '[^[:space:]]' OR f.external_url ~ '[?#]' THEN RAISE EXCEPTION 'Kalıcı dosya adresi gerekli.' USING ERRCODE='23514'; END IF;
    RETURN jsonb_build_object('id',f.id,'name',f.name,'version_ref',f.version_ref,'url',f.external_url);
END;
$$;

CREATE FUNCTION crm_material_evidence() RETURNS trigger LANGUAGE plpgsql  AS $$
DECLARE topic uuid; b builds%ROWTYPE;
BEGIN
    SELECT project_id INTO topic FROM opportunities WHERE id=NEW.opportunity_id FOR SHARE;
    NEW.evidence_snapshot:='{}'; NEW.build_project_id:=NULL;
    IF NEW.build_id IS NOT NULL THEN
        SELECT * INTO STRICT b FROM builds WHERE id=NEW.build_id FOR SHARE;
        IF b.project_id IS DISTINCT FROM topic THEN RAISE EXCEPTION 'Build fırsatın oyununa ait olmalı.' USING ERRCODE='23514'; END IF;
        NEW.build_project_id:=topic;
        NEW.evidence_snapshot:=jsonb_build_object('build',jsonb_build_object('id',b.id,'number',b.build_number,'label',b.version_label,
            'platform',b.platform,'commit_ref',b.commit_ref,'file',crm_file_evidence(b.file_id)));
    END IF;
    IF NEW.file_id IS NOT NULL THEN
        IF EXISTS(SELECT FROM files WHERE id=NEW.file_id AND project_id IS NOT NULL AND project_id IS DISTINCT FROM topic) THEN
            RAISE EXCEPTION 'Dosya fırsatın oyununa ait olmalı.' USING ERRCODE='23514';
        END IF;
        NEW.evidence_snapshot:=NEW.evidence_snapshot || jsonb_build_object('file',crm_file_evidence(NEW.file_id));
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER crm_material_evidence BEFORE INSERT ON opportunity_materials  FOR EACH ROW EXECUTE FUNCTION crm_material_evidence();

CREATE TRIGGER crm_material_no_truncate BEFORE TRUNCATE ON opportunity_materials
    FOR EACH STATEMENT EXECUTE FUNCTION crm_history_guard();
CREATE TRIGGER crm_activity_no_truncate BEFORE TRUNCATE ON activities
    FOR EACH STATEMENT EXECUTE FUNCTION crm_history_guard();