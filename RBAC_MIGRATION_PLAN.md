# EaseBrain RBAC migration plan

## Goal

Move EaseBrain from broad role checks such as `user_is_admin()` and `user_is_caregiver()` to server-enforced, capability-specific staff permissions. The migration must preserve current patient and caregiver access while making sensitive operations narrow, auditable, and independently testable.

## Current state

EaseBrain stores roles in `roles` and assignments in `user_roles`. Authorization is mainly based on `role_type`, with broad admin decorators and resource-level checks. JWT claims include roles, but the server remains the authorization boundary. Audit records exist in `audit_logs`, although many operational actions still use application logging rather than durable structured events.

The first governed workflow is now implemented for account deletion requests. It adds `deletion_requests` and `deletion_holds`, requires review before execution, checks retention eligibility and active holds, revokes sessions, scrubs direct account identifiers, and writes privacy-safe audit records.

## Target permission model

Add a `permissions` table and a `role_permissions` association table. Keep `roles` for human-facing role labels. Use stable permission keys rather than role names in server gates.

Initial permission keys:

- `therapist_application.review`
- `session_operations.manage`
- `communications.manage`
- `clinical_messages.manage`
- `compliance.audit`
- `compliance.deletion_review`
- `compliance.deletion_execute`
- `owner.staff_invite`
- `owner.security_diagnostics`
- `admin.user_support`

Add a server-side `require_permission()` decorator and a service helper that resolves active assignments in one query. Return generic 403 responses. Do not rely on JWT role claims for authorization because assignments can change after token issuance.

## Migration phases

### Phase 1: inventory and compatibility layer

1. Catalog every protected route and map it to a capability.
2. Add permission constants and a central resolver.
3. Add tests proving existing admin and caregiver behavior remains unchanged.
4. Keep `require_admin` as a temporary compatibility wrapper that delegates to a named permission.

### Phase 2: data model

1. Create `permissions` and `role_permissions` migrations.
2. Seed permissions with stable keys and descriptions.
3. Map the current Admin role to the initial compatibility permissions.
4. Add assignment metadata such as `assigned_by`, `assigned_at`, `expires_at`, and `is_active` to support least privilege and periodic review.
5. Add indexes on active user-role and role-permission lookups.

### Phase 3: route migration

Replace broad checks in this order:

1. Deletion review and execution.
2. Audit and export views.
3. Staff invitations and user management.
4. Notification and operations tools.
5. Clinical messaging and caregiver operations.
6. Moderation and community administration.

Each route must enforce its permission on the server. Frontend visibility can use the same permission response for usability, but it is not a security control.

### Phase 4: audit and review controls

Record actor ID, actor role or permission, route, event type, status, timestamp, and stable internal resource IDs. Exclude tokens, message bodies, meeting URLs, clinical notes, and exported data. Add bounded filters and pagination to audit views. Audit export actions without storing exported contents.

### Phase 5: rollout and removal

1. Run both compatibility and new permission checks in staging.
2. Compare denied and allowed decisions for each migrated route.
3. Review false denials with product and clinical owners.
4. Remove broad direct role checks after all mapped routes pass their contract tests.
5. Require quarterly access review and document break-glass procedures separately.

## Deletion-request contract now implemented

- Authenticated users may request deletion of their own account.
- Administrators may request deletion for another user.
- A second administrator must review the request.
- Execution requires a separate administrator and the literal confirmation `DELETE_ACCOUNT`.
- The configured retention period defaults to 30 days and is controlled by `DELETION_RETENTION_DAYS`.
- Active legal or safety holds block execution.
- Execution is idempotent for completed requests.
- Sessions and active role assignments are revoked.
- Direct account identifiers are scrubbed and the account is deactivated.
- Every request, review, hold change, and execution writes a durable privacy-safe `audit_logs` record.

## Required validation

Run Alembic upgrade against PostgreSQL, assert one migration head, run deletion service contract tests, run the existing backend CI gate, and execute a Gunicorn `/api/health` smoke test. Validate unauthorized access, self-review denial, retention blocking, hold blocking, duplicate-request idempotency, reviewer/executor separation, and audit metadata redaction.

The deletion executor currently performs account deactivation and direct-identifier scrubbing. A later data-retention implementation must add resource-specific erasure or anonymization policies for messages, notes, community content, exports, and safety records after legal, clinical, and organizational retention rules are approved.
