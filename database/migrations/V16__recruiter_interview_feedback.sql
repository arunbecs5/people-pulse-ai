INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM identity.roles r
JOIN identity.permissions p ON p.code = 'interview.feedback'
WHERE r.code = 'recruiter'
ON CONFLICT DO NOTHING;
