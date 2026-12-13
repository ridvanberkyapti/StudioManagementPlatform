DROP TRIGGER crm_user_owner ON users;
DROP TRIGGER crm_member_owner ON memberships;
DROP FUNCTION crm_keep_active_owner();
DROP TRIGGER crm_owner_rule ON opportunities;
DROP FUNCTION crm_validate_owner();
DROP FUNCTION crm_requires_owner(text,text);
