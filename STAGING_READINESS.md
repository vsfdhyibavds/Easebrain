# EaseBrain staging-readiness checklist

This checklist is the release gate for a non-production staging environment. It is intentionally separate from production credentials and services. Complete it against a dedicated Render staging service and a dedicated PostgreSQL database before promoting a release.

## 1. Scope and environment isolation

- [ ] Staging uses a separate Render web service, database, hostname, and storage from production.
- [ ] Staging has its own `DATABASE_URL`; it must never point to the production database.
- [ ] Staging secrets are separate from production `SECRET_KEY`, `JWT_SECRET_KEY`, SendGrid, and third-party credentials.
- [ ] `MOCK_EMAIL_MODE=true` is enabled unless a dedicated staging email provider/account is explicitly approved.
- [ ] No real patient, caregiver, dependent, crisis, or staff data is copied into staging. If representative data is needed, it is synthetic and documented.
- [ ] The staging frontend API URL points to the staging backend, not `easebrain-backend.onrender.com`.

## 2. Required staging configuration

Configure these in the Render staging dashboard or equivalent secret manager. Do not commit values to Git:

### Backend

- [ ] `FLASK_ENV=production` or the deployment-approved hardened mode.
- [ ] `FLASK_APP=app.py`.
- [ ] `DATABASE_URL` for the staging PostgreSQL instance.
- [ ] Strong, unique `SECRET_KEY`.
- [ ] Strong, unique `JWT_SECRET_KEY`.
- [ ] `FRONTEND_URL` set to the exact staging frontend origin.
- [ ] `VERIFY_BASE_URL` set to the staging verification URL.
- [ ] `SENDGRID_API_KEY` absent or staging-only when `MOCK_EMAIL_MODE=false`.
- [ ] `SENDER_EMAIL` is verified for the staging mail provider.
- [ ] `JWT_COOKIE_SECURE=true` and secure session-cookie settings are enabled for HTTPS staging.
- [ ] CORS allows the staging frontend only, plus any explicitly approved local-development origin.
- [ ] `WEB_CONCURRENCY` is sized for the staging plan.

### Frontend

- [ ] `VITE_BASE_URL` points to the staging API base URL.
- [ ] `VITE_API_BASE_URL` points to the staging API base URL.
- [ ] No secret is exposed through a `VITE_*` variable. Vite variables are public in the browser bundle.
- [ ] Production build uses the intended staging configuration and does not contain localhost API URLs.

## 3. Build and database release gate

- [ ] GitHub Actions is green for the exact commit being deployed.
- [ ] Frontend TypeScript compilation passes.
- [ ] Frontend lint passes.
- [ ] Frontend tests pass with coverage enabled.
- [ ] Frontend production build passes.
- [ ] Backend tests pass.
- [ ] The CI backend suite is green; legacy endpoint scripts that start or call a separate Flask process are run during staging smoke testing until converted to app-client tests.
- [ ] Migrations apply successfully from a clean PostgreSQL 16 database.
- [ ] Migration head matches the expected repository head: `m8n9o0p1q2r3`.
- [ ] Migrations are reviewed for destructive operations, data loss, lock duration, and rollback implications.
- [ ] Migration execution is performed before traffic is directed to the new application version.
- [ ] A database backup or provider snapshot exists before applying any non-trivial migration.

## 4. Deployment smoke tests

Record the timestamp, commit SHA, environment, and result for each check:

- [ ] `GET https://<staging-backend>/api/health` returns HTTP 200 and a healthy status.
- [ ] Detailed health endpoint reports expected database connectivity.
- [ ] Staging frontend loads without console errors or failed JavaScript chunks.
- [ ] Login succeeds with a synthetic staging account.
- [ ] Invalid login returns a safe error without leaking implementation details.
- [ ] Role-protected routes reject an unauthorised role.
- [ ] Admin dashboard loads its metrics and recent activity.
- [ ] Caregiver can view synthetic dependents and tasks only within the permitted scope.
- [ ] Search, create/edit/delete, and empty/error states work for the admin task and dependent pages.
- [ ] Messaging and crisis-support flows display the intended safety information and do not expose internal diagnostics.
- [ ] Email verification/password-reset flows use staging links and do not send to unintended recipients.
- [ ] Logout invalidates the client session and protected routes are inaccessible afterward.
- [ ] Browser network checks show API calls going only to the staging backend.

## 5. Security and privacy checks

- [ ] HTTPS is enforced and HTTP redirects correctly.
- [ ] Security headers, CORS, rate limiting, CSRF behavior, and cookie flags are verified in staging.
- [ ] No credentials, tokens, personal data, or crisis content appear in application logs.
- [ ] Error responses are structured and do not include stack traces in client responses.
- [ ] Admin audit logging records sensitive administrative actions.
- [ ] Database roles use least privilege for the application connection.
- [ ] Staging access is limited to the approved engineering, QA, and clinical/product reviewers.
- [ ] Test accounts and synthetic data are removed or retained under the documented staging retention policy.

## 6. Observability and operations

- [ ] Render deployment logs are accessible to the on-call owner.
- [ ] Health checks are configured for `/api/health` with an appropriate timeout.
- [ ] Error monitoring and alert routing are verified with a non-production test event.
- [ ] Database CPU, memory, connection count, and storage are visible.
- [ ] Slow requests and migration duration are recorded.
- [ ] A named owner is assigned for the staging release and rollback decision.
- [ ] Release commit SHA, migration head, deployment time, and smoke-test results are recorded.

## 7. Rollback plan

- [ ] Previous known-good application commit is identified.
- [ ] Application rollback procedure has been tested or documented in Render.
- [ ] Database rollback strategy is documented for every migration in the release.
- [ ] If a migration is irreversible, the forward-fix and restore-from-backup plan is approved before deployment.
- [ ] Rollback owner and escalation path are known.
- [ ] Post-rollback smoke tests are defined: health, login, one protected route, and database connectivity.

## 8. Promotion sign-off

| Area | Owner | Status | Evidence / link |
| --- | --- | --- | --- |
| CI checks |  | ☐ Pass |  |
| Database migration |  | ☐ Pass |  |
| Backend smoke tests |  | ☐ Pass |  |
| Frontend smoke tests |  | ☐ Pass |  |
| Security/privacy review |  | ☐ Pass |  |
| Observability |  | ☐ Pass |  |
| Rollback readiness |  | ☐ Pass |  |
| Product/clinical acceptance |  | ☐ Pass |  |

**Release decision:** ☐ Promote to production  ☐ Hold  

**Staging commit SHA:**  
**Migration head:**  
**Deployment date/time (UTC):**  
**Release owner:**  
**Approver:**  
