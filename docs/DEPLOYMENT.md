# Production deployment and smoke-test record

## Deployed environment (owner-reported)

The owner reports that TalentSync was deployed and manually tested on **2026-12-14**. The deployed URLs are [https://talentsync.meghnatomar.live](https://talentsync.meghnatomar.live) and [https://api.talentsync.meghnatomar.live](https://api.talentsync.meghnatomar.live/health). These are owner-observed deployment facts supplied for this documentation pass; they were not independently inspected from cloud consoles or reproduced here.

| Component | Owner-reported deployment |
|---|---|
| Frontend | React, TypeScript, Vite on Vercel; `https://talentsync.meghnatomar.live` |
| Backend | FastAPI on Azure VM; `https://api.talentsync.meghnatomar.live` |
| Host | Ubuntu 24.04 LTS, `Standard_B2als_v2`, 2 vCPU / 4 GiB RAM |
| Region | “India South Central” (owner-provided label; canonical Azure region identifier not independently verified) |
| Container and edge | Docker Compose, Caddy reverse proxy, Let's Encrypt TLS |
| Database | Neon managed PostgreSQL, Singapore region |
| DNS | Cloudflare; domain registrar: Name.com |
| Funding | Azure for Students credits and provider free-tier services (owner-reported); remaining credit, current quotas, and billing settings were not independently checked |
| Retrieval and NLP | CPU-based `all-MiniLM-L6-v2` inference, FAISS, NLTK stopwords and WordNet |
| Generative AI | `gemini-2.5-flash`; optional consent-gated API feature |
| Persistence | Docker named volumes for private resume storage, model/NLTK cache, logs, backups and Caddy data/configuration |

The source-controlled deployment configuration supports key topology details: one Uvicorn worker, API port exposed only on the private Compose network, Caddy publishing 80/443, explicit HTTPS frontend CORS, and named volumes. Repository configuration does not prove current cloud resource state, DNS, TLS, database region, budget, or secrets. The exact Azure location label should be reconciled with the portal's canonical region before public infrastructure documentation is treated as authoritative.

### Owner-observed cloud smoke checks

These are individual manual observations, not statistical benchmarks, service guarantees, or load/capacity tests.

| Check | Owner-reported result | Interpretation |
|---|---|---|
| Authenticated resume analysis | Cold application analysis: **8.413 s**; warm: **0.579 s**; identical ATS scores | Two requests only; no latency distribution, repeated-trial analysis, or concurrent load |
| Image-only synthetic PDF | EasyOCR activated; **80 words** extracted; warm OCR **7.4505 s**; end-to-end upload about **8.098 s** | Extraction correctly returned partial quality/warnings; word count is not accuracy |
| Persistence through API container restart | Session, resume DB record, and uploaded PDF remained available; original/downloaded SHA-256 matched | Verifies this restart/storage path; does not prove recovery after VM, volume, or database loss |
| Live Gemini from API container | Model `gemini-2.5-flash`; direct SDK response observed at **1.34 s** | Provider response timing only, not complete Coach or Roadmap generation latency |
| Manual browser acceptance | All **8** workflows listed below passed | Owner-performed, synthetic-content acceptance; not an automated test count |
| Resource snapshot after OCR | API container about **1.4 GiB RAM**; host about **2.1 GiB** available; **8.5 GiB** disk remaining | Point-in-time observation, not peak RAM, sustained headroom, or disk forecast |

The eight owner-reported browser workflows were: candidate registration/login; resume upload and ATS analysis; job recommendations and skill gaps; Resume Coach; Career Roadmap; persistence after refresh; recruiter job creation and batch screening; candidate comparison and CSV export. Synthetic test accounts and temporary credentials were removed after testing, according to the owner.

**Availability and release status:** deployment and controlled manual acceptance are complete, but this record does not establish unrestricted public launch clearance or adoption by real users. Dataset provenance/redistribution rights, including historical resume exposure and the job corpus, remain unresolved in the repository's [threat model](THREAT_MODEL.md). The privacy notice is a product notice draft, not legal review. Confirm rights, public privacy contact, hosting/provider terms, and any intended signup policy before unrestricted onboarding. Do not interpret CI, synthetic traffic, or owner smoke tests as user adoption.

Azure Student credits and provider free tiers are budget-limited and can change. They are not a promise of permanently free hosting. The 4 GiB VM is a constrained size for ML/OCR dependencies; observed smoke usage does not establish safe peak headroom or concurrent-user capacity. No uptime percentage, SLA, supported concurrency, or production load guarantee is claimed.

## Deployment topology

### Network boundary

```text
Browser -- HTTPS --> Vercel: talentsync.meghnatomar.live
   |                          |
   +-- credentialed API calls -+--> Caddy TLS proxy: api.talentsync.meghnatomar.live
                                        |
                                  one CPU-only FastAPI process
                               /       |       |       \
                          Neon PG   private PDF   model/NLTK   logs
                                     volume        cache       volume
```

The production Compose file pins the API to `linux/amd64`, runs one Uvicorn worker, and exposes port 8000 only to Caddy on a private Compose network. Caddy publishes ports 80/443, obtains HTTPS certificates, limits request bodies to 110 MB, and allows up to 300 seconds for an upstream response. The API liveness check has a five-minute startup grace period because heavyweight ML imports can make a cold start slow; `/ready?check=true` is a separate operator check. `restart: unless-stopped` restarts both services after a process or host restart. The subnet `172.30.50.0/24` and trusted proxy address must remain aligned in `compose.production.yaml` and `deploy/Caddyfile`; change them together if that network overlaps the VM's routes.

Persistent Docker volumes hold uploaded resume PDFs, model/NLTK caches, logs, backups, and Caddy certificates. The upload working directory is temporary. Do not expose the Docker socket, repository, logs, backups, or storage volume through Caddy or Vercel.

## Public-onboarding and data-provenance gate

The GitHub repository is public and its committed tree contains 2,484 PDF files under `datasets/Resume/`, `datasets/resumes.csv`, and `sample_resume/sample.pdf`. Repository history also contains a file explicitly identified in `docs/THREAT_MODEL.md` as a real candidate resume (`temp_resume.pdf`). I did not open or reproduce any resume contents. The owner has acknowledged the historical-resume concern subject to permission to share it publicly; that permission and rights for the repository datasets are not verified in this audit. This remains a public-data and licensing gate before real-user onboarding. Removing current files alone does not remove historical objects or existing public clones. No data or Git history was changed for this deployment work; any repository visibility change, dataset removal, or history remediation requires a separately reviewed owner decision.

**Provenance is not cleared.** The tracked `datasets/Resume/` tree contains 2,484 PDFs and `datasets/resumes.csv`; its structure/count and categories are consistent with the public [Kaggle “Resume Dataset”](https://www.kaggle.com/datasets/snehaanbhawal/resume-dataset) attributed to Sneha Anbhawal. A [third-party mirror's dataset card](https://huggingface.co/datasets/opensporks/resumes/blob/main/README.md) describes that source as scraped from LiveCareer and labels the mirror CC0, but neither the primary Kaggle license selection nor rights to the underlying LiveCareer material have been verified for these exact repository files. `sample_resume/sample.pdf` is separately described in project records as a dataset example; its row-level source and rights were not verified. The 2,277-row `datasets/jobs.csv` and corresponding retrieval index also lack a primary source/license citation in this repository. Public availability or a mirror's license label does not establish redistribution, processing, or commercial-use rights. Do not package or use these assets for a public deployment until the owner documents rights or approves a rights-cleared replacement. The Docker ignore rules already exclude resume PDFs/CSV and sample PDFs; they retain the job corpus and index because the current application uses them, so the unresolved job-corpus rights remain a deployment blocker.

Before unrestricted onboarding, publish an accurate privacy notice and retention/deletion explanation. Account deletion removes the user's current database records and stored files, but existing backups retain data until those backups expire or are securely deleted. Backups contain both the database and resume PDFs; store them on encrypted storage with restricted access and test restores only against a disposable database and storage directory.

The public `/privacy` notice is an implementation draft for user-facing transparency, not legal review. Before unrestricted onboarding, the operator must publish a verified private privacy contact, confirm hosting/processing locations and provider terms, and resolve the repository-data provenance and personal-data exposure above. Gemini is optional in the application and disabled when no backend API key is configured; the owner reports a successful synthetic provider request on the deployed API.

## Host and DNS setup (manual)

1. The owner reports the VM is already created on Azure for Students. If rebuilding it, use the Ubuntu Server 24.04 LTS x86-64 image and `Standard_B2als_v2` (2 vCPU, 4 GiB RAM); verify the canonical region in Azure Portal because the supplied deployment note says “India South Central,” while an earlier setup recipe used “Central India.” Review the current cost estimate and available student credit before creating resources. The 4 GiB host is constrained for this ML stack; the smoke-test RAM observation above is not a capacity test. Monitor memory during cold model/OCR checks. In the network security group, allow inbound TCP 80/443 and restrict SSH 22 to the operator's current IP; do not expose port 8000, PostgreSQL, or Docker. Install Docker Engine and Compose from Docker's official apt repository ([Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/)):

   ```bash
   sudo apt update
   sudo apt install -y ca-certificates curl
   sudo install -m 0755 -d /etc/apt/keyrings
   sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
   sudo chmod a+r /etc/apt/keyrings/docker.asc
   sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
   Types: deb
   URIs: https://download.docker.com/linux/ubuntu
   Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
   Components: stable
   Architectures: $(dpkg --print-architecture)
   Signed-By: /etc/apt/keyrings/docker.asc
   EOF
   sudo apt update
   sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
   sudo systemctl enable --now docker
   sudo docker run --rm hello-world
   sudo docker compose version
   ```

   Use `sudo docker` rather than granting a login user membership in the root-equivalent `docker` group. From the operator's workstation, connect with the private key kept locally:

   ```bash
   chmod 600 /path/to/azure-private-key.pem
   ssh -i /path/to/azure-private-key.pem <vm-ssh-user>@<azure-vm-public-ip>
   ```

2. In the DNS provider, add an `A` record for `api.talentsync.meghnatomar.live` to the VM's static public IP. In Vercel, add `talentsync.meghnatomar.live` as the production custom domain and apply the exact DNS records Vercel displays; wait until Vercel reports domain verification and TLS ready. Do not guess record values. Domain ownership, current DNS, VM SKU availability, disk encryption, and backups are not verified here.
3. Create a PostgreSQL project in the Neon console using its **Free** plan and choose a region deliberately; confirm current limits and that billing/paid compute are not enabled. On 2026-12-13, Neon listed Free as $0/no card with 100 CU-hours/project/month, 1 GB storage/project, and 5 GB egress/project; compute is suspended until the next month after the CU-hour or egress cap, rather than silently continuing on a paid plan ([current pricing and limit behavior](https://neon.com/pricing)). Verify those terms again in the console on deployment day. Record the pooled API connection string and direct migration connection string, but never paste them into chat or save them in Git. Clone the approved and published release only after the privacy/provenance gate is resolved. Use a shallow, filtered sparse checkout so the resume PDFs/CSV and sample PDF are not written to the VM checkout; it retains application code, `datasets/jobs.csv`, and the aligned FAISS assets required by the current build:

   ```bash
   git clone --depth 1 --filter=blob:none --no-checkout --branch deploy/production-readiness \
     https://github.com/MeghnaTomar17/talentsync-ai-resume-screening-platform.git talentsync
   cd talentsync
   git sparse-checkout init --no-cone
   git sparse-checkout set '/*' '!/datasets/Resume/' '!/datasets/resumes.csv' '!/sample_resume/'
   git checkout deploy/production-readiness
   test ! -e datasets/Resume && test ! -e datasets/resumes.csv && test ! -e sample_resume
   test -f datasets/jobs.csv && test -d faiss_index
   ```

   This checkout command assumes the deployment branch has been committed and pushed first. It does not remove historical blobs from GitHub. Because `datasets/jobs.csv` has no verified source/license, stop before building a public service until the owner documents its rights or approves a rights-cleared replacement and confirms the corresponding index alignment.

   At the repository root, create the server-only environment file and restrict it:

   ```bash
   cp .env.production.example .env.production
   chmod 600 .env.production
   $EDITOR .env.production
   ```

   Replace every database placeholder with the Neon connection value; URL-encode reserved password characters. Keep `sslmode=require` (or stricter) and `channel_binding=require`. Use the PostgreSQL driver prefix `postgresql+psycopg://`. Neon speaks PostgreSQL and supports Psycopg/SQLAlchemy; its connection strings require TLS. See [Neon's connection string guidance](https://github.com/neondatabase/website/blob/main/content/faqs/find-database-connection-string-url.md) and [SQLAlchemy's PostgreSQL/psycopg dialect](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html).

   The template uses Neon's pooled endpoint for the running API. For Alembic, use the direct Neon endpoint as `DATABASE_URL` for the migration command (without the `-pooler` hostname); never put either value in Git, command history, screenshots, or frontend settings.

   **Environment checklist:** `.env.production.example` is the complete backend template. Required secret: runtime pooled `DATABASE_URL` (and the direct URL only temporarily for Alembic). Required deployment values: `APP_ENV=production`, exact HTTPS `CORS_ORIGINS`, `SESSION_COOKIE_SECURE=true`, and the persistent/private storage and model/cache paths shown in the template. The remaining limits, session/audit retention, single-worker rate limits, and recruiter bounds have safe explicit values there; change only after a reviewed need. Optional secret: `GEMINI_API_KEY` (blank disables provider calls; the deployed owner-reported environment completed a synthetic live call). Optional private data: `TALENTSYNC_METRICS_EXCLUDE_EMAILS` (operator/synthetic emails; never expose it to Vercel). Vercel's only required build variable is public `VITE_API_BASE_URL=https://api.talentsync.meghnatomar.live`; it is not a secret. Keep the Azure SSH private key on the operator's machine. Never paste secrets into chat, screenshots, or Git.

### Google OAuth rollout runbook

Google sign-in remains disabled unless `GOOGLE_OAUTH_ENABLED=true` and all credentials below are configured. Configure it only after the API and frontend domains are serving HTTPS:

1. In Google Cloud Console, create or select a project, configure the OAuth consent screen, and create an OAuth **Web application** client. Add this exact authorized redirect URI: `https://api.talentsync.meghnatomar.live/auth/google/callback`. The flow is server-side; do not add a JavaScript origin for the frontend unless Google Console explicitly requires it for a separate feature. For initial testing, keep the consent screen in Testing and add only controlled test accounts. Move to production publishing only after reviewing Google's verification and consent requirements.
2. Put the Web client ID and secret only in the API's server-side `.env.production`. Set `GOOGLE_OAUTH_ENABLED=true`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` to the exact callback above, and `GOOGLE_FRONTEND_URL=https://talentsync.meghnatomar.live`. Generate a separate random `GOOGLE_OAUTH_SESSION_SECRET` of at least 32 characters. Keep `GOOGLE_OAUTH_SESSION_SECRET` distinct from the application session secret and do not place any of these values in Vercel `VITE_*` variables.
3. Confirm `https://talentsync.meghnatomar.live` is included exactly in `CORS_ORIGINS`, then recreate the API container so it reads the configuration. The redirect URI in Google Cloud Console must exactly match the backend value, including scheme, host, path, and trailing-slash behavior (the configured path has no trailing slash).
4. Before enabling signup for all users, verify the configured Google project audience/publishing state, authorized redirect URI, and test-user list in the console. Test using a synthetic account: new-user role onboarding, existing linked-account sign-in, explicit linking after current-password confirmation, duplicate-email rejection, cancellation/retry, and sign-out. Confirm cookies are Secure, HttpOnly, and SameSite=Lax over HTTPS. Do not use a real candidate resume in authentication testing.
5. To roll back the feature flag, set `GOOGLE_OAUTH_ENABLED=false` and recreate the API container; password login remains available. Do not downgrade migration `0005` after any passwordless Google account has been created: its downgrade intentionally refuses to remove the authentication data. Back up the database before any schema rollback and use the established disposable restore-validation procedure first.

Google sign-in uses the OpenID Connect authorization-code flow with `openid email profile`, state/nonce validation, and S256 PKCE. Google `sub` is the linked identity key; a matching email is never silently linked to an existing account. New users choose a candidate or recruiter role in a short-lived onboarding step. This setup is opt-in and has not been exercised against the owner's production Google project as part of local implementation validation.

4. In Vercel project settings, select **Hobby** for this personal, non-commercial prototype; confirm current usage limits and do not enable paid add-ons. The Hobby plan is limited to personal/non-commercial use under [Vercel's terms](https://vercel.com/legal/terms). Set the project root to `frontend/`, production branch to `deploy/production-readiness`, build command to `npm run build`, output directory to `dist`, and production environment variable `VITE_API_BASE_URL=https://api.talentsync.meghnatomar.live`. `VITE_*` values are embedded in browser code, so this must be only the public API URL, never a secret. After linking the approved repository/project, deploy from `frontend/` with `npx vercel@latest deploy --prod` (Vercel will prompt for account/project linking if needed). Verify the Vercel CLI's current flow in its [official deployment guide](https://vercel.com/docs/projects/deploy-from-cli). Use only the custom production domain for authenticated beta; Vercel preview origins are intentionally excluded from API CORS.

   For zero out-of-pocket use, leave Azure subscription/payment selection on Azure for Students, set Cost Management budget alerts below the remaining $100 credit, and check actual accrued costs after deployment. Alerts are notifications, not a hard stop; monitor and deallocate the VM when intentionally idle, noting attached disks/public IPs may still incur charges. Neon and Vercel must remain on their Free/Hobby plans; check current quotas in each console before accepting uploads or traffic. Do not add a card, enable paid autoscaling, or upgrade a plan. Vercel Hobby permits only personal/non-commercial use; stop and obtain a permitted plan before any commercial use. Azure currently documents `Standard_B2als_v2` as 2 vCPU and 4 GiB; confirm Central India availability in the create-VM page because subscription/region availability can differ ([Microsoft size table](https://learn.microsoft.com/azure/virtual-machines/sizes/general-purpose/basv2-series)).

## Deploy or update the API

Run from the repository root after installing Docker and completing DNS/database setup:

```bash
docker compose -f compose.production.yaml build --pull
```

Prepare the persistent NLTK cache once (repeat if that volume is replaced):

```bash
docker compose -f compose.production.yaml run --rm --no-deps api \
  python -m nltk.downloader -d /var/cache/talentsync/nltk_data stopwords wordnet
```

Apply migrations before serving traffic. Enter the Neon **direct** URL securely at the terminal prompt; do not put it in shell history:

```bash
read -rsp 'Neon direct DATABASE_URL: ' DATABASE_URL; printf '\n'
export DATABASE_URL
docker compose -f compose.production.yaml run --rm --no-deps -e DATABASE_URL api alembic upgrade head
unset DATABASE_URL
```

Start services and inspect state:

```bash
docker compose -f compose.production.yaml up -d
docker compose -f compose.production.yaml ps
docker compose -f compose.production.yaml logs --tail=100 api caddy
curl --fail --silent --show-error https://api.talentsync.meghnatomar.live/health
curl --fail --silent --show-error 'https://api.talentsync.meghnatomar.live/ready?check=true' | jq
```

Readiness should show the migrated database, FAISS/index state, and NLTK cleaning mode. Gemini may show `not_configured`; deterministic workflows remain usable. If the container stays unhealthy after its five-minute grace period, inspect logs; do not mask the failure by changing retrieval mode. Verify persistence across `docker compose restart api` using only disposable synthetic accounts/files.

## Environment and authentication checklist

`.env.production.example` enumerates the backend settings plus runtime cache variables. Key choices:

- `APP_ENV=production`; `SESSION_COOKIE_SECURE=true`; explicit HTTPS-only `CORS_ORIGINS=["https://talentsync.meghnatomar.live"]`; never `*`.
- Neon PostgreSQL via `psycopg`, TLS enabled. Use a pooled host for API traffic and the direct host for Alembic migrations.
- `STORAGE_DIR=/var/lib/talentsync/storage` and `LOG_DIR=/var/log/talentsync` are persistent private volumes; `UPLOAD_DIR=/tmp/talentsync/uploads` is temporary.
- `HF_HOME`, `NLTK_DATA`, and `HOME` direct Hugging Face, NLTK, and EasyOCR caches to the persistent cache volume. Prepare NLTK corpora explicitly; sentence-transformer and EasyOCR weights download on first use and remain cached. Warm/test them before beta; outbound model-host access is needed until caches are populated.
- `GEMINI_API_KEY` is blank by default. Configure it only in the protected backend environment after separate quota/usage approval. Never set it in Vercel.
- Upload/page/OCR limits, request limits, AI daily limit, session/audit retention, and recruiter bounds are explicit; keep one worker because limits are per-process.

CSRF has no environment switch: the frontend sends `X-Requested-With: XMLHttpRequest` and cookies; the backend requires that header on state-changing calls and allows only configured CORS origins. The deployed frontend and API hostnames are subdomains of the same registrable domain; the API cookie is HttpOnly, Secure in production, and SameSite=Lax. The React API client uses `withCredentials`. The API key is read only by backend settings/provider code.

## Gemini quota and graceful degradation

Gemini is an optional feature and the deployment configuration names `gemini-2.5-flash`. The owner reports a successful synthetic live provider request from the API container (direct SDK response 1.34 seconds); this is not a full Coach/Roadmap route latency benchmark. The owner also previously ran the four opt-in live integration checks successfully (separate from CI). This documentation pass did not invoke Gemini. Keep the API key only in protected backend configuration. AI routes check purpose-specific consent before provider calls. Resume Coach removes email addresses, phone numbers, and links; Roadmap uses skill/gap inputs rather than full resume text. The API enforces 20 provider requests per user per 24 hours and 10 AI requests/minute per session; the latter is in-memory and therefore assumes one worker. Provider requests have a 30-second timeout, one extra retry only for transient failures, and no retry for provider quota/rate-limit errors. Saved generations remain readable without a new provider call. There is no verified project-wide spend cap or usage alert recorded here; monitor quota and usage, and disable the provider if limits or cost controls are unclear.

## Repeatable synthetic smoke checks

Use synthetic accounts with `example.com` addresses and a synthetic PDF; never use a repository resume file. In the browser, verify that a candidate can register/sign in, upload, view extracted text, run analysis, and delete the resume/account. Verify that a recruiter can register/sign in, create a synthetic job, batch screen synthetic PDFs, retry/rescore, export, and delete the job/account. Using the React UI exercises cookies, CORS, CSRF, Vercel routing, ownership checks, and user-visible errors together. Save no personal data in test accounts.

The Docker health check verifies liveness only; it does not initialize the embedding model. For a new image or infrastructure change, make one synthetic analysis request and one OCR-enabled synthetic image-PDF upload to warm caches and verify first-use network access. Then verify storage and cached assets survive an API restart. The owner reports that these classes of checks were manually exercised on the deployed service as summarized above; the commands below are reproducibility guidance and were not executed in this documentation pass.

The already-existing opt-in tests can be run with synthetic content from the development workstation (not the production DB) when the owner has approved provider usage and confirmed current quota/terms. Do not put the key in shell history, a file, Vercel, or chat:

```powershell
$secureKey = Read-Host 'Gemini API key' -AsSecureString
$keyPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
try {
  $env:GEMINI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($keyPointer)
  $env:RUN_GEMINI_LIVE = '1'
  .\.venv\Scripts\python.exe -m pytest tests\manual\test_gemini_live.py tests\manual\test_gemini_api_live.py -q
} finally {
  Remove-Item Env:GEMINI_API_KEY, Env:RUN_GEMINI_LIVE -ErrorAction SilentlyContinue
  [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($keyPointer)
}
```

There are four opt-in tests (Coach/Roadmap service and API). The owner previously ran all four successfully; this command is documented for a future manual check only and was not run again here.

### Copyable synthetic checks

These commands are for the Linux VM after the privacy gate, Compose startup, and migration. They create only fictitious accounts/content. Keep the temporary cookie and PDF files private and remove them after the run.

```bash
API=https://api.talentsync.meghnatomar.live
STAMP="$(date -u +%Y%m%d%H%M%S)"
PASS='Synthetic!TestPass2026'
umask 077
mkdir -m 700 -p /tmp/talentsync-cookies

# Create a synthetic PDF with the app's already-installed PyMuPDF, then copy it to the VM.
docker compose -f compose.production.yaml exec api python -c \
  'import fitz; d=fitz.open(); p=d.new_page(); p.insert_text((72,72), "Taylor Example\\nSynthetic QA Resume\\nSkills: Python, SQL, testing, communication\\nExperience: Fictional software projects only."); d.save("/tmp/talentsync-synthetic.pdf")'
docker compose -f compose.production.yaml cp api:/tmp/talentsync-synthetic.pdf /tmp/talentsync-synthetic.pdf

# Register and authenticate a disposable candidate. Registration creates a session cookie.
EMAIL="phase4-${STAMP}@example.com"
curl -fsS -c /tmp/talentsync-candidate.cookie -H 'X-Requested-With: XMLHttpRequest' \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASS\",\"display_name\":\"Taylor Example\",\"role\":\"candidate\"}" \
  "$API/auth/register" >/dev/null

# Upload a synthetic resume and run deterministic resume analysis (no Gemini call).
RESUME_ID="$(curl -fsS -b /tmp/talentsync-candidate.cookie -H 'X-Requested-With: XMLHttpRequest' \
  -F 'enable_ocr=false' -F 'file=@/tmp/talentsync-synthetic.pdf;type=application/pdf' \
  "$API/resumes" | jq -r '.data.id')"
printf '%s' '{"resume_text":"Taylor Example. Synthetic QA resume. Skills: Python, SQL, testing, communication. Fictional software projects only."}' >/tmp/talentsync-analysis.json
curl -fsS -b /tmp/talentsync-candidate.cookie -H 'X-Requested-With: XMLHttpRequest' \
  -H 'Content-Type: application/json' --data-binary @/tmp/talentsync-analysis.json \
  "$API/analyze_resume" | jq '.success, .data.ats_score'

# Persisted-file check: save this hash, restart, download, and compare the hashes.
sha256sum /tmp/talentsync-synthetic.pdf
docker compose -f compose.production.yaml restart api
curl -fsS -b /tmp/talentsync-candidate.cookie \
  "$API/resumes/$RESUME_ID/versions/1/file" -o /tmp/talentsync-after-restart.pdf
sha256sum /tmp/talentsync-after-restart.pdf
```

The two SHA-256 values should match. For recruiter validation, register a separate synthetic account with role `recruiter`, sign in through the Vercel UI, create a fictional job, batch-screen only generated synthetic PDFs, and verify retry/rescore/export and deletion. Use separate `example.com` addresses and delete both accounts after verifying. To exercise OCR, generate a synthetic image-only PDF (not a repository sample) and upload with OCR enabled.

For a small **warm API-request concurrency check** (not a capacity benchmark), create ten unique synthetic candidate accounts. Registration is limited to five/minute/IP, so the loop waits 13 seconds between creations. It writes each cookie jar privately:

```bash
for I in $(seq 1 10); do
  EMAIL="load-${STAMP}-${I}@example.com"
  curl -fsS -c "/tmp/talentsync-cookies/user-${I}.cookie" \
    -H 'X-Requested-With: XMLHttpRequest' -H 'Content-Type: application/json' \
    -d "{\"email\":\"$EMAIL\",\"password\":\"$PASS\",\"display_name\":\"Load Test $I\",\"role\":\"candidate\"}" \
    "$API/auth/register" >/dev/null
  sleep 13
done
```

Use the same synthetic analysis body above. Run each profile with distinct authenticated users:

```bash
export API
for N in 1 5 10; do
  seq 1 "$N" | xargs -P "$N" -I '{}' sh -c \
    'curl -fsS -b "/tmp/talentsync-cookies/user-$1.cookie" -H "X-Requested-With: XMLHttpRequest" -H "Content-Type: application/json" --data-binary @/tmp/talentsync-analysis.json -o /dev/null -w "%{http_code} %{time_total}s\\n" "$API/analyze_resume"' _ '{}'
done
docker stats --no-stream
free -h
nproc
```

This records response code and per-request wall time for one, five and ten simultaneous authenticated analyses after warm-up. It is a smoke check only. Monitor whole-host RAM and CPU as well as Docker container values. Remove the accounts and temporary artifacts after the check:

```bash
for I in $(seq 1 10); do
  curl -fsS -X DELETE -b "/tmp/talentsync-cookies/user-${I}.cookie" \
    -H 'X-Requested-With: XMLHttpRequest' -H 'Content-Type: application/json' \
    -d "{\"password\":\"$PASS\"}" "$API/auth/me" >/dev/null
done
rm -f /tmp/talentsync-candidate.cookie /tmp/talentsync-analysis.json \
  /tmp/talentsync-synthetic.pdf /tmp/talentsync-after-restart.pdf
rm -rf /tmp/talentsync-cookies
```

Do not run the existing `scripts/load_check.py` against production: it reads the unverified tracked `sample_resume/sample.pdf`.

## Known limits and required measurements

- The deployment and manual smoke checks are owner-reported; this repository does not contain cloud-console attestations, DNS/TLS certificates, database credentials, or billing evidence. A named Docker volume is not an off-host backup; a current scheduled encrypted off-host backup and disaster-recovery drill were not provided as verified deployment results.
- API rate limits are in-memory per process; keep one worker and modest beta concurrency. Email verification and password reset are not implemented; restrict onboarding or add verified account recovery before unrestricted signup.
- ML/model imports and first downloads affect cold start. The reported 1.4 GiB container memory was observed after a smoke OCR test, not measured as a peak. No production load profile, safe concurrency, uptime percentage, SLA, or latency objective is established. The 8.413 s cold and 0.579 s warm analysis observations are single requests, not distributions.
- Request-size limits do not cap total disk usage. Monitor free storage; the app has no per-account storage quota.
- Resume/job data provenance and redistribution rights are unresolved, and an earlier audit identified resume data in public Git history. Do not infer public-launch clearance from a live endpoint or successful synthetic checks.
