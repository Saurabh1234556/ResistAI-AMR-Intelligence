# Phase 3.6.1 PostgreSQL Integration & Security Audit Limitations

1. **Docker permissions**: Docker Engine requires `sudo docker` because the current user was intentionally not added to the `docker` group (which grants root-equivalent privileges).
2. **Frontend JWT storage**: The React frontend stores the JWT access token in `localStorage` (`resistai_token`) for SPA convenience; this trades off XSS exposure risk vs `HttpOnly` cookies (mitigated by strict React escaping and no `dangerouslySetInnerHTML`, and documented for future hardening).
3. **Synchronous analysis execution**: Project analyses (`POST /projects/{id}/analyses`) execute synchronously in the request lifecycle; long-running jobs would benefit from a background worker queue in production.
4. **Non-clinical status**: All ML predictions and SHAP attributions remain strictly research/surveillance outputs, with `meropenem` marked `exploratory_only`.
