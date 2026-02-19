---
name: deploy
description: >
  Deployment checklist and procedure. Use when deploying to staging or
  production. Covers pre-deploy checks, deployment steps, and post-deploy
  verification. Invoke explicitly with /deploy.
disable-model-invocation: true
---

## Deployment Procedure

⚠️ This skill requires explicit invocation. Claude will never auto-deploy.

### Pre-Deploy Checklist
- [ ] All tests pass on the branch being deployed
- [ ] No CRITICAL or HIGH security findings in the latest review
- [ ] Database migrations are backward-compatible (if any)
- [ ] Environment variables are set in the target environment
- [ ] Feature flags are configured for the target environment
- [ ] CHANGELOG or release notes updated
- [ ] PR is approved (if applicable)

### Deploy Steps
1. Verify the build succeeds: run the project's build command
2. Run the full test suite one final time
3. Tag the release (if applicable): `git tag -a vX.Y.Z -m "Release X.Y.Z"`
4. Deploy using the project's deployment method:
   - Docker: build image, push to registry, update deployment
   - Serverless: deploy function
   - Static: build and push to CDN
   - Kubernetes: apply manifests
5. Wait for health checks to pass

### Post-Deploy Verification
- [ ] Health check endpoint returns 200
- [ ] Key user flows work (smoke test)
- [ ] No new errors in error tracking (Sentry, etc.)
- [ ] No elevated error rates in monitoring
- [ ] Performance metrics are within normal range

### Rollback Procedure
If issues are detected:
1. Revert to previous deployment immediately
2. Verify rollback health checks pass
3. Investigate the issue on the failed build
4. Do not re-deploy until the issue is resolved and reviewed

### Report
```
## Deployment Report

**Version:** [version/tag]
**Environment:** [staging/production]
**Status:** [SUCCESS / ROLLED BACK]

**Pre-deploy checks:** All passed ✅ / Issues ❌
**Deployment time:** [duration]
**Health check:** Passed ✅ / Failed ❌
**Smoke test:** Passed ✅ / Failed ❌

**Notes:** [any relevant details]
```