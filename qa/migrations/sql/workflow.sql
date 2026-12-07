CREATE FUNCTION rd_lock_scope() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    col text;
BEGIN
IF TG_OP='DELETE' AND TG_TABLE_NAME <> 'questions' THEN
    RAISE EXCEPTION 'Geçmiş kayıt silinemez.' USING ERRCODE='23514';
END IF;
IF TG_OP='UPDATE' THEN
    FOREACH col IN ARRAY TG_ARGV LOOP
        IF to_jsonb(NEW)->col IS DISTINCT FROM to_jsonb(OLD)->col THEN
            RAISE EXCEPTION 'Tarihsel bağlantı değiştirilemez: %',col USING ERRCODE='23514';
        END IF;
    END LOOP;
END IF;
UPDATE organizations SET updated_at=statement_timestamp() WHERE id=COALESCE(NEW.organization_id,OLD.organization_id);
IF TG_OP='DELETE' THEN RETURN OLD; END IF;
RETURN NEW;
END $$;

CREATE TRIGGER rd_a_scope BEFORE INSERT OR UPDATE OR DELETE ON builds FOR EACH ROW EXECUTE FUNCTION rd_lock_scope('id','organization_id','created_at','project_id','platform','build_number','file_id','built_at','commit_ref','version_label');

CREATE TRIGGER rd_a_scope BEFORE INSERT OR UPDATE OR DELETE ON releases FOR EACH ROW EXECUTE FUNCTION rd_lock_scope('id','organization_id','created_at','project_id','platform','correction_of_id','correction_reason');

CREATE TRIGGER rd_a_scope BEFORE INSERT OR UPDATE OR DELETE ON release_checks FOR EACH ROW EXECUTE FUNCTION rd_lock_scope('id','organization_id','created_at','release_id');

CREATE TRIGGER rd_a_scope BEFORE INSERT OR UPDATE OR DELETE ON bugs FOR EACH ROW EXECUTE FUNCTION rd_lock_scope('id','organization_id','created_at','project_id','build_id','participant_id','session_id');

CREATE TRIGGER rd_a_scope BEFORE INSERT OR UPDATE OR DELETE ON test_sessions FOR EACH ROW EXECUTE FUNCTION rd_lock_scope('id','organization_id','created_at','build_id');

CREATE TRIGGER rd_a_scope BEFORE INSERT OR UPDATE OR DELETE ON test_participants FOR EACH ROW EXECUTE FUNCTION rd_lock_scope('id','organization_id','created_at','session_id','contact_id','tester_member_id');

CREATE TRIGGER rd_a_scope BEFORE INSERT OR UPDATE OR DELETE ON questions FOR EACH ROW EXECUTE FUNCTION rd_lock_scope('id','organization_id','created_at','session_id');

CREATE TRIGGER rd_a_scope BEFORE INSERT OR UPDATE OR DELETE ON responses FOR EACH ROW EXECUTE FUNCTION rd_lock_scope('id','organization_id','created_at','session_id','participant_id','question_id');

CREATE FUNCTION rd_build() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF TG_OP='INSERT' AND NEW.status<>'available' OR (TG_OP='UPDATE' AND OLD.status='retired' AND
   (NEW.client_visible OR (to_jsonb(NEW)-ARRAY['client_visible','updated_at']) IS DISTINCT FROM (to_jsonb(OLD)-ARRAY['client_visible','updated_at']))) THEN
    RAISE EXCEPTION 'Emekli build değiştirilemez.' USING ERRCODE='23514';
END IF;
IF NOT EXISTS (SELECT FROM files WHERE id=NEW.file_id AND project_id=NEW.project_id AND (NEW.status='retired' OR archived_at IS NULL) FOR SHARE) THEN
    RAISE EXCEPTION 'Build dosyası aynı projede ve etkin olmalıdır.' USING ERRCODE='23514';
END IF;
RETURN NEW;
END $$;

CREATE TRIGGER rd_build BEFORE INSERT OR UPDATE ON builds FOR EACH ROW EXECUTE FUNCTION rd_build();

CREATE FUNCTION rd_gate(rel uuid, candidate uuid) RETURNS TABLE(reason text) LANGUAGE sql VOLATILE AS $$
    SELECT 'Geçerli candidate build ve etkin dosyası gerekir.' WHERE NOT EXISTS (
        SELECT FROM builds b JOIN files f ON f.id=b.file_id WHERE b.id=candidate AND b.status='available' AND f.archived_at IS NULL)
    UNION ALL SELECT 'Eksik kontrol: '||c.title FROM release_checks c WHERE c.release_id=rel AND c.required AND c.state='todo'
    UNION ALL SELECT 'Eski veya erişilemeyen kanıt: '||c.title FROM release_checks c
        LEFT JOIN files f ON f.id=c.evidence_file_id WHERE c.release_id=rel AND c.state='done'
        AND (c.stale OR (c.category='technical' AND c.evidence_build_id IS DISTINCT FROM candidate)
          OR (c.evidence_build_id IS NOT NULL AND c.evidence_build_id IS DISTINCT FROM candidate) OR f.archived_at IS NOT NULL)
    UNION ALL SELECT 'Açık '||b.severity||' hata: '||b.title FROM bugs b WHERE b.build_id=candidate
        AND b.severity IN ('critical','blocker') AND b.status IN ('open','triaged','in_progress','resolved','reopened');
$$;

CREATE FUNCTION rd_release() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    reasons text;
BEGIN
IF TG_OP='INSERT' AND NEW.state<>'preparing' OR TG_OP='UPDATE' AND OLD.state IN ('released','cancelled') THEN
    RAISE EXCEPTION 'Yayın başlangıcı veya son durumu geçersiz.' USING ERRCODE='23514';
END IF;
IF NEW.correction_of_id IS NOT NULL AND NOT EXISTS (SELECT FROM releases WHERE id=NEW.correction_of_id AND state='released') THEN
    RAISE EXCEPTION 'Düzeltme yayımlanmış bir sürümü göstermelidir.' USING ERRCODE='23514';
END IF;
IF NEW.candidate_build_id IS DISTINCT FROM OLD.candidate_build_id THEN
    IF NEW.candidate_build_id IS NOT NULL AND NOT EXISTS (SELECT FROM builds b JOIN files f ON f.id=b.file_id WHERE b.id=NEW.candidate_build_id AND b.status='available' AND f.archived_at IS NULL) THEN
    RAISE EXCEPTION 'Aday build etkin olmalıdır.' USING ERRCODE='23514';
END IF;
    IF OLD.state='ready' THEN NEW.state:='preparing'; END IF;
END IF;
IF TG_OP='UPDATE' AND NEW.state<>OLD.state AND NOT ((OLD.state='preparing' AND NEW.state IN ('ready','cancelled')) OR (OLD.state='ready' AND NEW.state IN ('preparing','released','cancelled'))) THEN
    RAISE EXCEPTION 'Geçersiz yayın durumu geçişi.' USING ERRCODE='23514';
END IF;
IF NEW.state IN ('ready','released') THEN
    SELECT string_agg(reason,E'\n') INTO reasons FROM rd_gate(NEW.id,NEW.candidate_build_id);
    IF reasons IS NOT NULL THEN RAISE EXCEPTION '%' ,reasons USING ERRCODE='23514'; END IF;
END IF;
IF NEW.state='released' THEN NEW.released_at:=statement_timestamp(); ELSE NEW.released_at:=NULL; END IF;
RETURN NEW;
END $$;

CREATE TRIGGER rd_release BEFORE INSERT OR UPDATE ON releases FOR EACH ROW EXECUTE FUNCTION rd_release();

CREATE FUNCTION rd_check() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    parent releases%ROWTYPE;
BEGIN
SELECT * INTO parent FROM releases WHERE id=NEW.release_id;
IF parent.state IN ('released','cancelled') THEN
    RAISE EXCEPTION 'Kapanmış yayının kontrol listesi kilitlidir.' USING ERRCODE='23514';
END IF;
IF NEW.evidence_build_id IS NOT NULL AND NOT EXISTS (SELECT FROM builds WHERE id=NEW.evidence_build_id AND project_id=parent.project_id) THEN
    RAISE EXCEPTION 'Kanıt build başka projeye ait.' USING ERRCODE='23514';
END IF;
IF NEW.evidence_file_id IS NOT NULL AND NOT EXISTS (SELECT FROM files WHERE id=NEW.evidence_file_id AND project_id=parent.project_id AND (NEW.stale OR archived_at IS NULL) FOR SHARE) THEN
    RAISE EXCEPTION 'Kanıt dosyası geçersiz.' USING ERRCODE='23514';
END IF;
IF NEW.state='done' THEN
    IF NEW.category='functional' AND NEW.evidence_build_id IS NULL THEN
        NEW.evidence_build_id:=parent.candidate_build_id;
        IF NEW.evidence_build_id IS NULL THEN
            RAISE EXCEPTION 'İşlevsel test için aday build gerekir.' USING ERRCODE='23514';
        END IF;
    END IF;
    IF NEW.stale OR (NEW.category='technical' AND NEW.evidence_build_id IS NULL) OR (NEW.evidence_build_id IS NOT NULL AND NEW.evidence_build_id IS DISTINCT FROM parent.candidate_build_id) THEN
    RAISE EXCEPTION 'Tamamlanan kontrol için güncel build kanıtı gerekir.' USING ERRCODE='23514';
END IF;
END IF;
IF NEW.state='waived' THEN
    IF NOT EXISTS (SELECT FROM memberships m JOIN users u ON u.id=m.user_id JOIN projects p ON p.id=parent.project_id WHERE m.id=NEW.waived_by_id AND m.active AND u.is_active AND (m.role='admin' OR (m.role='project_manager' AND p.manager_member_id=m.id)) AND m.id::text=current_setting('studio.actor',true)) THEN
    RAISE EXCEPTION 'Muafiyet için yetkili proje yöneticisi veya yönetici gerekir.' USING ERRCODE='42501';
END IF;
END IF;
RETURN NEW;
END $$;

CREATE TRIGGER rd_check BEFORE INSERT OR UPDATE ON release_checks FOR EACH ROW EXECUTE FUNCTION rd_check();

CREATE FUNCTION rd_candidate_changed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF OLD.candidate_build_id IS DISTINCT FROM NEW.candidate_build_id THEN
    UPDATE release_checks SET state='todo',stale=true,waived_by_id=NULL,waiver_reason='',updated_at=statement_timestamp()
    WHERE release_id=NEW.id AND (category='technical' OR evidence_build_id IS NOT NULL)
    AND (evidence_build_id IS DISTINCT FROM NEW.candidate_build_id OR state='waived');
END IF;
RETURN NULL;
END $$;

CREATE TRIGGER rd_candidate AFTER UPDATE OF candidate_build_id ON releases FOR EACH ROW EXECUTE FUNCTION rd_candidate_changed();

CREATE FUNCTION rd_recheck() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    candidate uuid; rel uuid; file_key uuid;
BEGIN
CASE TG_TABLE_NAME
    WHEN 'bugs' THEN candidate:=NEW.build_id;
    WHEN 'builds' THEN candidate:=NEW.id;
    WHEN 'release_checks' THEN rel:=NEW.release_id;
    WHEN 'files' THEN file_key:=NEW.id;
END CASE;
UPDATE releases x SET state='preparing',updated_at=statement_timestamp() WHERE x.state='ready'
    AND (x.id=rel OR x.candidate_build_id=candidate OR (file_key IS NOT NULL AND (
      EXISTS (SELECT FROM builds b WHERE b.id=x.candidate_build_id AND b.file_id=file_key)
      OR EXISTS (SELECT FROM release_checks c WHERE c.release_id=x.id AND c.evidence_file_id=file_key))))
    AND EXISTS (SELECT FROM rd_gate(x.id,x.candidate_build_id));
RETURN NULL;
END $$;

CREATE TRIGGER rd_gate AFTER INSERT OR UPDATE ON bugs FOR EACH ROW EXECUTE FUNCTION rd_recheck();

CREATE TRIGGER rd_gate AFTER UPDATE OF status ON builds FOR EACH ROW EXECUTE FUNCTION rd_recheck();

CREATE TRIGGER rd_gate AFTER INSERT OR UPDATE ON release_checks FOR EACH ROW EXECUTE FUNCTION rd_recheck();

CREATE TRIGGER rd_gate AFTER UPDATE OF archived_at ON files FOR EACH ROW EXECUTE FUNCTION rd_recheck();

CREATE FUNCTION rd_file() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF OLD.project_id IS DISTINCT FROM NEW.project_id AND (OLD.project_id IS NOT NULL OR EXISTS (SELECT FROM deliverable_submissions s JOIN deliverables d ON d.id=s.deliverable_id WHERE s.evidence_file_id=OLD.id AND d.project_id IS DISTINCT FROM NEW.project_id)) THEN
    RAISE EXCEPTION 'Dosyanın proje kapsamı değiştirilemez.' USING ERRCODE='23514';
END IF;
IF (NEW.archived_at,NEW.external_url,NEW.version_ref) IS DISTINCT FROM (OLD.archived_at,OLD.external_url,OLD.version_ref) THEN
    UPDATE organizations SET updated_at=statement_timestamp() WHERE id=NEW.organization_id;
    IF (NEW.external_url,NEW.version_ref) IS DISTINCT FROM (OLD.external_url,OLD.version_ref) AND (
        EXISTS (SELECT FROM builds WHERE file_id=NEW.id) OR EXISTS (SELECT FROM release_checks WHERE evidence_file_id=NEW.id)
        OR EXISTS (SELECT FROM bugs WHERE evidence_file_id=NEW.id)) THEN
    RAISE EXCEPTION 'Build dosyasının tarihsel bağlantısı kilitlidir.' USING ERRCODE='23514';
END IF;
END IF;
RETURN NEW;
END $$;

CREATE TRIGGER rd_file BEFORE UPDATE ON files FOR EACH ROW EXECUTE FUNCTION rd_file();

CREATE FUNCTION rd_session() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF TG_OP='INSERT' AND NEW.status<>'draft' OR TG_OP='UPDATE' AND (OLD.status IN ('closed','cancelled') OR (OLD.status<>NEW.status AND NOT ((OLD.status='draft' AND NEW.status IN ('open','cancelled')) OR (OLD.status='open' AND NEW.status IN ('closed','cancelled'))))) THEN
    RAISE EXCEPTION 'Oturum geçişi geçersiz.' USING ERRCODE='23514';
END IF;
IF (TG_OP='INSERT' OR NEW.status='open') AND NOT EXISTS (SELECT FROM builds b JOIN files f ON f.id=b.file_id WHERE b.id=NEW.build_id AND b.status='available' AND f.archived_at IS NULL) THEN
    RAISE EXCEPTION 'Oturum için kullanılabilir build gerekir.' USING ERRCODE='23514';
END IF;
IF TG_OP='UPDATE' AND OLD.status='open' AND (to_jsonb(NEW)-ARRAY['status','updated_at']) IS DISTINCT FROM (to_jsonb(OLD)-ARRAY['status','updated_at']) THEN
    RAISE EXCEPTION 'Açılmış oturumun koşulları değiştirilemez.' USING ERRCODE='23514';
END IF;
RETURN NEW;
END $$;

CREATE TRIGGER rd_session BEFORE INSERT OR UPDATE ON test_sessions FOR EACH ROW EXECUTE FUNCTION rd_session();

CREATE FUNCTION rd_question() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF (SELECT status FROM test_sessions WHERE id=COALESCE(NEW.session_id,OLD.session_id))<>'draft' THEN
    RAISE EXCEPTION 'Açılmış oturumun soruları kilitlidir.' USING ERRCODE='23514';
END IF;
IF TG_OP='DELETE' THEN RETURN OLD; END IF; RETURN NEW;
END $$;

CREATE TRIGGER rd_question BEFORE INSERT OR UPDATE OR DELETE ON questions FOR EACH ROW EXECUTE FUNCTION rd_question();

CREATE FUNCTION rd_own_tester(member uuid, contact uuid) RETURNS boolean LANGUAGE sql STABLE AS $$
 SELECT EXISTS (SELECT FROM memberships m JOIN users u ON u.id=m.user_id JOIN contacts c ON c.linked_user_id=u.id AND c.organization_id=m.organization_id
 WHERE m.id=member AND c.id=contact AND m.active AND u.is_active AND m.role='tester' AND m.id::text=current_setting('studio.actor',true));
$$;

CREATE FUNCTION rd_participant() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    sess test_sessions%ROWTYPE;
BEGIN
SELECT * INTO sess FROM test_sessions WHERE id=NEW.session_id;
IF TG_OP='UPDATE' AND current_setting('studio.redact',true)='yes' AND rd_own_tester(OLD.tester_member_id,OLD.contact_id)
   AND (to_jsonb(NEW)-ARRAY['device_text','overall_comment','video_file_id','status','updated_at']) =
       (to_jsonb(OLD)-ARRAY['device_text','overall_comment','video_file_id','status','updated_at'])
   AND NEW.device_text='' AND NEW.overall_comment='' AND NEW.video_file_id IS NULL
   AND NEW.status=(CASE WHEN OLD.status IN ('invited','started') THEN 'withdrawn' ELSE OLD.status END) THEN
    RETURN NEW;
END IF;
IF sess.status IN ('closed','cancelled') THEN
    RAISE EXCEPTION 'Kapanmış oturumda katılımcı değiştirilemez.' USING ERRCODE='23514';
END IF;
IF TG_OP='INSERT' THEN
    IF NEW.status<>'invited' OR NEW.consent_at IS NOT NULL THEN
    RAISE EXCEPTION 'Davet rıza veya katılım başlatamaz.' USING ERRCODE='23514';
END IF;
    IF NEW.tester_member_id IS NOT NULL AND NOT EXISTS (SELECT FROM contacts c JOIN memberships m ON m.user_id=c.linked_user_id JOIN users u ON u.id=m.user_id WHERE c.id=NEW.contact_id AND m.id=NEW.tester_member_id AND m.active AND u.is_active AND m.role='tester') THEN
    RAISE EXCEPTION 'Testçi hesabı davet edilen kişiyle eşleşmiyor.' USING ERRCODE='23514';
END IF;
ELSE
    IF NOT rd_own_tester(NEW.tester_member_id,NEW.contact_id) THEN
    RAISE EXCEPTION 'Yalnız davetli testçi kendi katılımını değiştirebilir.' USING ERRCODE='42501';
END IF;
    IF OLD.status IN ('completed','withdrawn') OR NOT ((OLD.status='invited' AND NEW.status IN ('started','withdrawn')) OR (OLD.status='started' AND NEW.status IN ('started','completed','withdrawn'))) THEN
    RAISE EXCEPTION 'Katılımcı geçişi geçersiz.' USING ERRCODE='23514';
END IF;
    IF NEW.status<>'withdrawn' AND (sess.status<>'open' OR statement_timestamp()<sess.opens_at OR statement_timestamp()>=sess.closes_at) THEN
    RAISE EXCEPTION 'Test oturumu yanıt süresi dışında.' USING ERRCODE='23514';
END IF;
    IF OLD.status='invited' AND NEW.status='started' THEN
        IF NEW.consent_at IS NULL THEN
    RAISE EXCEPTION 'Başlamak için açık rıza gerekir.' USING ERRCODE='23514';
END IF;
        NEW.consent_at:=statement_timestamp();
    ELSIF NEW.consent_at IS DISTINCT FROM OLD.consent_at THEN
        RAISE EXCEPTION 'Rıza zamanı değiştirilemez.' USING ERRCODE='23514';
    END IF;
END IF;
IF NEW.consent_at IS NULL AND (NEW.device_text<>'' OR NEW.overall_comment<>'' OR NEW.played_minutes IS NOT NULL OR NEW.video_file_id IS NOT NULL) THEN
    RAISE EXCEPTION 'Katılım verileri için rıza gerekir.' USING ERRCODE='23514';
END IF;
IF NEW.video_file_id IS NOT NULL AND NOT EXISTS (SELECT FROM files f JOIN builds b ON b.project_id=f.project_id WHERE b.id=sess.build_id AND f.id=NEW.video_file_id AND f.owner_member_id=NEW.tester_member_id AND f.visibility='internal' AND f.archived_at IS NULL) THEN
    RAISE EXCEPTION 'Video kanıtı testçiye ve projeye ait olmalıdır.' USING ERRCODE='23514';
END IF;
IF NEW.status='completed' AND EXISTS (SELECT FROM questions q WHERE q.session_id=NEW.session_id AND q.required AND NOT EXISTS (SELECT FROM responses a WHERE a.question_id=q.id AND a.participant_id=NEW.id)) THEN
    RAISE EXCEPTION 'Zorunlu cevaplar eksik.' USING ERRCODE='23514';
END IF;
RETURN NEW;
END $$;

CREATE TRIGGER rd_participant BEFORE INSERT OR UPDATE ON test_participants FOR EACH ROW EXECUTE FUNCTION rd_participant();

CREATE FUNCTION rd_response() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF TG_OP='UPDATE' AND current_setting('studio.redact',true)='yes'
   AND NEW.text_value='[anonimleştirildi]' AND OLD.rating_value IS NULL
   AND (to_jsonb(NEW)-ARRAY['text_value','updated_at'])=(to_jsonb(OLD)-ARRAY['text_value','updated_at'])
   AND EXISTS (SELECT FROM test_participants p WHERE p.id=OLD.participant_id AND rd_own_tester(p.tester_member_id,p.contact_id)) THEN
    RETURN NEW;
END IF;
IF NOT EXISTS (SELECT FROM test_participants p WHERE p.id=NEW.participant_id AND rd_own_tester(p.tester_member_id,p.contact_id)) THEN
    RAISE EXCEPTION 'Yalnız kendi cevaplarınızı değiştirebilirsiniz.' USING ERRCODE='42501';
END IF;
IF NOT EXISTS (SELECT FROM test_participants p JOIN test_sessions s ON s.id=p.session_id WHERE p.id=NEW.participant_id AND s.id=NEW.session_id AND p.status='started' AND p.consent_at IS NOT NULL AND s.status='open' AND statement_timestamp()>=s.opens_at AND statement_timestamp()<s.closes_at) THEN
    RAISE EXCEPTION 'Yanıt için etkin katılım ve açık oturum gerekir.' USING ERRCODE='23514';
END IF;
IF NOT EXISTS (SELECT FROM questions q WHERE q.id=NEW.question_id AND q.session_id=NEW.session_id AND ((q.kind='rating' AND NEW.rating_value IS NOT NULL) OR (q.kind='text' AND NEW.rating_value IS NULL))) THEN
    RAISE EXCEPTION 'Soru türü veya oturum yanıtla uyuşmuyor.' USING ERRCODE='23514';
END IF;
RETURN NEW;
END $$;

CREATE TRIGGER rd_response BEFORE INSERT OR UPDATE ON responses FOR EACH ROW EXECUTE FUNCTION rd_response();

CREATE FUNCTION rd_bug() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF TG_OP='INSERT' AND (NEW.status<>'open' OR NOT EXISTS (SELECT FROM builds WHERE id=NEW.build_id AND status='available')) THEN
    RAISE EXCEPTION 'Yeni hata etkin build üzerinde açık başlamalıdır.' USING ERRCODE='23514';
END IF;
IF TG_OP='INSERT' AND NEW.session_id IS NOT NULL AND NOT EXISTS (
    SELECT FROM test_sessions WHERE id=NEW.session_id AND status='open'
        AND opens_at<=statement_timestamp() AND statement_timestamp()<closes_at) THEN
    RAISE EXCEPTION 'Oturum kaynaklı hata için açık zaman aralığı gerekir.' USING ERRCODE='23514';
END IF;
IF TG_OP='INSERT' AND NEW.participant_id IS NOT NULL AND NOT EXISTS (
    SELECT FROM test_participants WHERE id=NEW.participant_id AND status IN ('started','completed') AND consent_at IS NOT NULL) THEN
    RAISE EXCEPTION 'Katılımcı kaynaklı hata için rızalı katılım gerekir.' USING ERRCODE='23514';
END IF;
IF TG_OP='UPDATE' THEN
    IF OLD.status IN ('closed','duplicate','not_applicable') THEN
    RAISE EXCEPTION 'Son durumdaki hata değiştirilemez.' USING ERRCODE='23514';
END IF;
    IF NEW.status<>OLD.status AND NOT ((OLD.status='open' AND NEW.status='triaged') OR (OLD.status='triaged' AND NEW.status IN ('in_progress','duplicate','not_applicable')) OR (OLD.status IN ('in_progress','reopened') AND NEW.status=CASE WHEN OLD.status='reopened' THEN 'in_progress' ELSE 'resolved' END) OR (OLD.status='resolved' AND NEW.status IN ('verified','reopened')) OR (OLD.status='verified' AND NEW.status IN ('closed','reopened'))) THEN
    RAISE EXCEPTION 'Geçersiz hata durumu geçişi.' USING ERRCODE='23514';
END IF;
END IF;
IF NEW.status IN ('resolved','verified','closed') AND NEW.fixed_build_id IS NULL OR NEW.status IN ('verified','closed') AND NEW.verified_build_id IS NULL THEN
    RAISE EXCEPTION 'Düzeltme ve doğrulama build kayıtları gerekir.' USING ERRCODE='23514';
END IF;
IF NEW.fixed_build_id IS DISTINCT FROM OLD.fixed_build_id AND NOT EXISTS (SELECT FROM builds WHERE id=NEW.fixed_build_id AND status='available') OR NEW.verified_build_id IS DISTINCT FROM OLD.verified_build_id AND NOT EXISTS (SELECT FROM builds WHERE id=NEW.verified_build_id AND status='available') THEN
    RAISE EXCEPTION 'Yeni düzeltme veya doğrulama build kaydı etkin olmalıdır.' USING ERRCODE='23514';
END IF;
IF NEW.evidence_file_id IS NOT NULL AND NOT EXISTS (SELECT FROM files WHERE id=NEW.evidence_file_id AND project_id=NEW.project_id AND archived_at IS NULL) THEN
    RAISE EXCEPTION 'Hata kanıtı aynı projeye ait olmalıdır.' USING ERRCODE='23514';
END IF;
IF NEW.duplicate_of_id IS NOT NULL AND EXISTS (
    WITH RECURSIVE chain(id,next_id) AS (
        SELECT id,duplicate_of_id FROM bugs WHERE id=NEW.duplicate_of_id
        UNION SELECT b.id,b.duplicate_of_id FROM bugs b JOIN chain c ON b.id=c.next_id)
    SELECT FROM chain WHERE id=NEW.id
) THEN RAISE EXCEPTION 'Tekrar hata zinciri döngü oluşturuyor.' USING ERRCODE='23514'; END IF;
RETURN NEW;
END $$;

CREATE TRIGGER rd_bug BEFORE INSERT OR UPDATE ON bugs FOR EACH ROW EXECUTE FUNCTION rd_bug();

CREATE FUNCTION rd_derived_audit() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF (TG_TABLE_NAME='releases' AND OLD.state='ready' AND NEW.state='preparing') OR
       (TG_TABLE_NAME='release_checks' AND (to_jsonb(NEW)->>'stale')::boolean AND to_jsonb(NEW) IS DISTINCT FROM to_jsonb(OLD)) THEN
    INSERT INTO audit_events (id,created_at,updated_at,organization_id,actor_member_id,action,entity_type,entity_id,
        before_json,after_json,request_id,happened_at)
    VALUES(gen_random_uuid(),now(),now(),NEW.organization_id,nullif(current_setting('studio.actor',true),'')::uuid,
        CASE WHEN TG_TABLE_NAME='releases' THEN 'release.preparing' ELSE 'release.evidence_stale' END,
        TG_TABLE_NAME,NEW.id,to_jsonb(OLD),to_jsonb(NEW),coalesce(nullif(current_setting('studio.request',true),''),gen_random_uuid()::text),now());
END IF;
RETURN NULL;
END $$;

CREATE TRIGGER rd_history AFTER UPDATE ON releases FOR EACH ROW EXECUTE FUNCTION rd_derived_audit();

CREATE TRIGGER rd_history AFTER UPDATE ON release_checks FOR EACH ROW EXECUTE FUNCTION rd_derived_audit();
