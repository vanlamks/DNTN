# Credit Risk PCA V10 — Frontend production + RBAC

## Roles (default from `scripts/seed_rbac.py`)

| Feature | Guest | USER | STAFF | ANALYST | ADMIN |
| --- | --- | --- | --- | --- | --- |
| Predict / own SHAP | Yes | Yes | Yes | Yes | Yes |
| Personal prediction history | No | Yes | Yes | Yes | Yes |
| Customer lookup (identifier) | No | No | Yes | No | Yes |
| Web portfolio / segmentation | No | No | No | Yes | Yes |
| Model calibration/distribution/fairness | No | No | No | Yes | Yes |
| Manage users, grant/revoke roles, lock accounts | No | No | No | No | Yes |
| Audit log | No | No | No | No | Yes |

Frontend menu and protected routes enforce user experience but **are not the security boundary**. Backend independently checks Bearer token and roles/permissions for each sensitive API. No self-registration may assign elevated roles. Role changes take effect on the server immediately; a previously logged-in user's cached menu may remain stale until re-login. An API denial always prevails.

## New backend admin endpoints
- `GET /api/v1/admin/users` — ADMIN only, limited to 200 accounts, no emails or password hashes returned.
- `POST /api/v1/admin/users/{id}/roles` with `{ "role":"STAFF" }` — ADMIN only.
- `DELETE /api/v1/admin/users/{id}/roles/{role}` — ADMIN only, cannot remove last active ADMIN.
- `PUT /api/v1/admin/users/{id}/status` with `{ "status":"DISABLED" }` — ADMIN only; cannot deactivate yourself or the last active ADMIN.

Admin operations are audit logged. Role names are validated, and clients cannot send role grants through `/auth/register`.

## Build on Windows 11 (Node/npm installed)

```powershell
cd D:\DNTN\Credit_Risk_PCA_V10\credit-risk-v6
powershell -ExecutionPolicy Bypass -File .\scripts\build_frontend_windows.ps1
```

Expected: `frontend/dist/index.html` exists and the script prints `PRODUCTION BUILD VERIFIED`. On this artifact-building environment, npm install could not access registry.npmjs.org (DNS EAI_AGAIN). **Production frontend build is unverified in this archive**, even though the project includes a reproducible build script. Never call `npm run dev` a production deployment.

In production, the static files in `frontend/dist` must be served by a web server. Proxy `/api/` to backend port 8000; Vite's development proxy does **not** apply after `npm run build`. Example config in `deploy/nginx.conf.example` is only a starting point and needs HTTPS/TLS before deploying publicly.

## Database and backend

This update introduces no migration after V9; it uses existing users, roles, user_roles and audit_logs tables. Apply existing Alembic heads before running, and execute `python -m scripts.seed_rbac` if not already seeded. Keep `.env` local and out of Git/ZIP.

Run API from repo root (`python -m uvicorn backend.main:app --port 8000`) and test `/health` and `/docs`. When changing security-sensitive endpoints, validate against a PostgreSQL 17 test database before internet exposure.

## Verification required on target machine
1. Run production build script, confirm `dist/index.html`.
2. Login separately with USER, STAFF, ANALYST and ADMIN accounts.
3. Verify page permissions by typing restricted URLs directly.
4. Call restricted endpoints directly with role-specific Bearer tokens; expect 401 without token and 403 without permission.
5. Confirm admin grants and disables user, audit log captures changes, and no password hash/PII is returned.
6. Confirm React SPA route fallback and `/api/v1` reverse proxy in production.

## Known boundaries
- No production HTTPS deployment or browser E2E has been performed in this sandbox.
- Administrative accounts need to be created securely by an operator. There are no default admin credentials.
- Some pre-existing backend endpoints may require a further privacy and penetration-test review before handling real financial data.
