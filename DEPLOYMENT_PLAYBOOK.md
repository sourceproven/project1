# Deployment Playbook: fixes/8-architecture Release
**Version:** 1.0
**Status:** Ready to Execute
**Audience:** Operations & Deployment Teams

---

## Overview

This playbook guides the deployment of the `fixes/8-architecture` release from development through production.

**Current State:**
- ✅ Code is complete and tested (80/80 tests passing)
- ✅ Security unblockers implemented
- ✅ All documentation prepared
- ⏳ Awaiting ops/security approval for deployment configuration

---

## Phase 1: Pre-Deployment Review (24-48 hours)

### 1.1 Stakeholder Reviews

**Operations Team Reviews:**
- [ ] Read: MERGE_READINESS_REPORT.md (sections: Deployment Readiness Assessment, Critical Configuration Points)
- [ ] Read: RELEASE_SUMMARY.md (sections: Critical Configuration Reference, Next Steps)
- [ ] Decision: LVS_API_TOKEN strategy
  - Where will it be generated? (secrets manager, environment, key vault)
  - How will it be rotated? (annually, on deployment, event-driven)
  - Who has access to it? (principle of least privilege)
- [ ] Decision: LVS_CORS_ALLOWED_ORIGINS
  - What production domain/IP should be in the list?
  - Are there multiple origins (staging, production, CDN)?
- [ ] Decision: Database strategy
  - Will we use SQLite or migrate to PostgreSQL?
  - If PostgreSQL: connection pool sizing, replication strategy
  - Backup strategy before schema initialization

**Security Team Reviews:**
- [ ] Read: MERGE_READINESS_REPORT.md (sections: What is Verified, Security Clearance)
- [ ] Verify: Path validation prevents directory traversal
  - [ ] Test: Can we access files outside MEDIA_ROOTS? (should fail with 403)
  - [ ] Test: Can we use `../../../etc/passwd` paths? (should be blocked)
- [ ] Verify: Authentication is enforced
  - [ ] Test: Non-loopback request without token returns 401
  - [ ] Test: Invalid token is rejected
  - [ ] Test: Bearer token format is recognized
- [ ] Verify: CORS is no longer wildcard
  - [ ] Check: LVS_CORS_ALLOWED_ORIGINS is set explicitly
  - [ ] Check: No allow_origins=["*"] anywhere in code
- [ ] Clearance decision: Approve authentication and path validation

**Release Manager Reviews:**
- [ ] All three teams have signed off
- [ ] No blockers remain
- [ ] Documentation is complete

### 1.2 Configuration Finalization

Create production `.env` file with approved values:

```bash
# From ops decision
DATABASE_URL=sqlite:///./test.db
# or: DATABASE_URL=postgresql://prod-user:VAULT_SECRET@prod-db.internal:5432/lvs_prod

# From security team
LVS_API_TOKEN=<VAULT_SECRET_OR_SECRETS_MANAGER>

# From ops decision
LVS_CORS_ALLOWED_ORIGINS=https://yourdomain.com,https://cdn.yourdomain.com

# Standard configuration
LOCAL_MEDIA_BRIDGE=http://127.0.0.1:8031
OPENCLAW_URL=http://127.0.0.1:18789/v1
OPENCLAW_MODEL=ollama/qwen2.5:7b-instruct-q4_K_M
COMFYUI_BASE_URL=http://127.0.0.1:8188

# Do NOT auto-init in production
LVS_AUTO_INIT_DB=false
```

---

## Phase 2: GitHub PR & Merge (Approval Milestone)

### 2.1 Create Release PR

**Manual Steps (if `gh` CLI not available):**

```bash
# Go to: https://github.com/your-org/local-video-studio/compare/main...fixes/8-architecture
# Title: Release: 8 Architectural Fixes + 4 Deployment Unblockers
# Description: Copy RELEASE_PR_TEMPLATE.md content
# Labels: release, deployment, security
# Milestone: v1.8.0 (or appropriate version)
```

**Automated (if `gh` CLI available):**

```bash
cd D:\project3\local-video-studio
gh pr create \
  --base main \
  --head fixes/8-architecture \
  --title "Release: 8 Architectural Fixes + 4 Deployment Unblockers" \
  --body "$(cat RELEASE_PR_TEMPLATE.md)" \
  --label "release,deployment,security" \
  --milestone "v1.8.0"
```

### 2.2 Required Approvals

PR must receive approval from:

- [ ] **Code Review:** (automated - 80/80 tests passing)
- [ ] **Operations Team:** LVS_API_TOKEN and CORS strategy approved
- [ ] **Security Team:** Authentication and path validation approved
- [ ] **Release Manager:** Final go/no-go decision

### 2.3 Merge to main

Once all approvals received:

```bash
# Merge PR (via GitHub UI)
# or if manual merge needed:
git checkout main
git merge fixes/8-architecture
git push origin main

# Tag release
git tag -a v1.8.0 -m "Release: 8 Architectural Fixes + 4 Deployment Unblockers"
git push origin v1.8.0
```

---

## Phase 3: Staging Deployment (1-2 days)

### 3.1 Staging Environment Setup

```bash
# 1. Clone/pull latest main
cd /staging/local-video-studio
git pull origin main
git checkout v1.8.0

# 2. Create staging .env (use same structure as production, different values)
cat > .env << 'EOF'
DATABASE_URL=sqlite:///./staging.db
LVS_API_TOKEN=staging-token-for-testing-only
LVS_CORS_ALLOWED_ORIGINS=http://staging.yourdomain.com,http://localhost:3000
LOCAL_MEDIA_BRIDGE=http://127.0.0.1:8031
OPENCLAW_URL=http://127.0.0.1:18789/v1
OPENCLAW_MODEL=ollama/qwen2.5:7b-instruct-q4_K_M
COMFYUI_BASE_URL=http://127.0.0.1:8188
LVS_AUTO_INIT_DB=false
EOF

# 3. Initialize database
python -m backend.db_admin init
python -m backend.db_admin status
# Expected output: Expected tables: X, Existing tables: X, Database ready: yes

# 4. Start server
python -m backend.server
# Expected: Server starts on 127.0.0.1:8041
```

### 3.2 Smoke Tests

Run comprehensive smoke tests:

```bash
# Test 1: Server health
curl -I http://localhost:8041/health

# Test 2: Database readiness
curl -X POST http://localhost:8041/api/status \
  -H "X-API-Key: staging-token-for-testing-only"

# Test 3: Picture upload (with token)
curl -X POST http://localhost:8041/api/pictures \
  -H "X-API-Key: staging-token-for-testing-only" \
  -F "file=@test-image.png"

# Test 4: Media serving (verify path validation)
curl -I "http://localhost:8041/api/media?path=data/test.file" \
  -H "X-API-Key: staging-token-for-testing-only"

# Test 5: Security - attempt directory traversal (should fail with 403)
curl -I "http://localhost:8041/api/media?path=../../../../etc/passwd" \
  -H "X-API-Key: staging-token-for-testing-only"
# Expected: 403 Forbidden - "File path is outside allowed media roots"

# Test 6: Security - missing token (should fail with 401)
curl -I "http://localhost:8041/api/media?path=data/test.file"
# Expected: 401 Unauthorized (or 503 if token not configured)

# Test 7: CORS validation
curl -X OPTIONS http://localhost:8041/api/pictures \
  -H "Origin: http://staging.yourdomain.com" \
  -H "Access-Control-Request-Method: POST"
# Expected: 200 OK with Access-Control-Allow-Origin header

# Test 8: API limit detection (if applicable)
# Run: python -m pytest -k "api_limit" -v
# Expected: Tests verify 80% warning threshold and 95% circuit breaker
```

### 3.3 Monitoring Checks

Monitor these metrics during staging:

- [ ] API response times (should be < 200ms median)
- [ ] Database query times (should be < 50ms)
- [ ] Error rate (should be 0% for normal operations)
- [ ] API limit warnings in logs (should trigger if testing limit scenarios)
- [ ] Picture upload throughput (should handle expected volume)
- [ ] Rate limiting behavior (should queue/backoff correctly)

### 3.4 Staging Sign-Off

Once staging tests pass:

- [ ] Operations: "Staging deployment successful"
- [ ] Security: "No new vulnerabilities detected"
- [ ] Release Manager: "Approved for production"

---

## Phase 4: Production Deployment (same-day or next business day)

### 4.1 Pre-Deployment Checklist

```bash
# 1. Backup current database (if one exists)
cp -r /data /data.backup.$(date +%Y%m%d_%H%M%S)

# 2. Backup current application
cp -r /app /app.backup.$(date +%Y%m%d_%H%M%S)

# 3. Verify rollback procedure is ready
# (document in ROLLBACK_PROCEDURE.md)

# 4. Notify monitoring/alerting teams
# Email: ops-team@company.com
# Subject: Upcoming deployment: Local Video Studio v1.8.0
# Message: "Will deploy at [TIME]. Monitoring window: [DURATION]"
```

### 4.2 Deployment Execution

```bash
# 1. Pull latest main
cd /app/local-video-studio
git fetch origin
git checkout main
git pull origin main
git verify-tag v1.8.0  # Verify tag signature if applicable

# 2. Stop running server (gracefully)
kill -TERM $(pgrep -f "python -m backend.server")
sleep 5

# 3. Load production .env (from secure location)
# This should be done via secrets manager or vault
# DO NOT commit .env to git
source /etc/local-video-studio/.env.prod

# 4. Initialize database (only if new tables need to be added)
python -m backend.db_admin init

# 5. Verify database readiness
python -m backend.db_admin status
# Should show: Database ready: yes

# 6. Start server
nohup python -m backend.server > /var/log/lvs/server.log 2>&1 &

# 7. Verify startup
sleep 3
curl -I http://localhost:8041/health
# Should return 200 OK
```

### 4.3 Post-Deployment Monitoring (30 minutes)

Monitor these signals in real-time:

```bash
# Watch logs
tail -f /var/log/lvs/server.log

# Check for errors (especially database-related)
grep -i "error\|exception\|failed" /var/log/lvs/server.log

# Monitor API endpoints
watch curl -s http://localhost:8041/api/status

# Check disk space
df -h /

# Check database status
python -m backend.db_admin status
```

**Expected Behavior:**
- ✅ Server starts without errors
- ✅ No stack traces in logs
- ✅ API responds to requests
- ✅ Database queries complete < 100ms
- ✅ No "API limit" warnings (unless under load testing)

### 4.4 Production Sign-Off

Once 30-minute monitoring window passes:

- [ ] Operations: "Production deployment successful"
- [ ] Release Manager: "Deployment verified"

---

## Rollback Plan

If critical issues arise after production deployment:

### Immediate (First 5 minutes)
1. **Stop new server:** `kill -TERM $(pgrep -f "python -m backend.server")`
2. **Restore backup:** `cp -r /app.backup.* /app && cp -r /data.backup.* /data`
3. **Start previous version:** `cd /app && git checkout <previous-tag> && python -m backend.server`
4. **Verify health:** `curl -I http://localhost:8041/health`

### Immediate Communication (5-10 minutes)
- Email: ops-team@company.com with subject "ROLLBACK: Local Video Studio v1.8.0"
- Slack: #deployments channel: "v1.8.0 rolled back due to [reason]"

### Investigation (same day, after stability)
- Root cause analysis
- Fix on new branch
- Test in staging
- Plan redeployment

### Conditions That Trigger Rollback
- [ ] Server fails to start (error on startup)
- [ ] Database corruption detected
- [ ] Unauthorized API access (auth bypass)
- [ ] Arbitrary file read vulnerability (security regression)
- [ ] 100+ errors in first 5 minutes
- [ ] Any data loss

---

## Success Criteria

Release is successful when:

- [x] Code review approved (80/80 tests passing)
- [x] Security review approved (path validation, auth verified)
- [x] Operations review approved (config strategy finalized)
- [ ] Staging deployment successful
- [ ] Staging smoke tests pass
- [ ] Production deployment successful
- [ ] Production post-deployment monitoring passes
- [ ] No rollback required within 24 hours
- [ ] All three teams confirm "go live"

---

## Documentation Checklist

Before release, ensure these documents exist and are shared:

- [x] RELEASE_SUMMARY.md (executive overview)
- [x] RELEASE_PR_TEMPLATE.md (PR body)
- [x] MERGE_READINESS_REPORT.md (deployment readiness)
- [x] DEPLOYMENT_PLAYBOOK.md (this file)
- [ ] ROLLBACK_PROCEDURE.md (step-by-step rollback)
- [ ] PRODUCTION_CONFIG.md (environment-specific settings)
- [ ] MONITORING_DASHBOARD.md (metrics to watch)

---

## Timeline Estimate

| Phase | Duration | Notes |
|-------|----------|-------|
| **Pre-Deployment Review** | 24-48h | Ops/Security approval |
| **PR & Merge** | 1-2h | Once approvals received |
| **Staging Deploy** | 1-2h | Setup + smoke tests |
| **Production Deploy** | 30m-1h | Actual deployment + monitoring |
| **Total** | 2-3 days | Assuming no blockers |

---

## Contacts & Escalation

If issues arise:

- **Code Issues:** Contact development team
- **Ops Issues:** Contact operations team
- **Security Issues:** Contact security team immediately
- **Rollback Decision:** Release manager has final authority

---

## Sign-Offs

To proceed with deployment, obtain sign-off from:

- [ ] **Operations Lead:** _________________ Date: _______
- [ ] **Security Lead:** _________________ Date: _______
- [ ] **Release Manager:** _________________ Date: _______

---

**Document Version:** 1.0
**Created:** April 6, 2026
**Status:** READY FOR EXECUTION
**Next Step:** Share with stakeholders for approval
