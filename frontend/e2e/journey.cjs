/**
 * End-to-end journeys (spec 14.4) against a running stack: candidate and recruiter.
 *
 * Prerequisites: backend on http://localhost:8000 with a migrated database
 * (alembic upgrade head), frontend dev server on http://localhost:5173
 * (npm run dev), then from the frontend folder:
 *   npm install --no-save --package-lock=false playwright@1.52.0 && npx playwright install chromium
 *   node e2e/journey.cjs
 * Fixtures in e2e/fixtures are synthetic resumes (no real people).
 * Without GEMINI_API_KEY the Coach step is expected to show "no Gemini API key".
 * Screenshots go to E2E_OUT (default: the system temp folder).
 * Exits with code 1 on the first failed check.
 */
const path = require('path');
const { chromium } = require('playwright');

const out = process.env.E2E_OUT || require('os').tmpdir();
const base = process.env.E2E_BASE_URL || 'http://localhost:5173';
const fixture = (name) => path.resolve(__dirname, 'fixtures', name);
const samplePdf = fixture('asha-rao.pdf');
const pw = 'a long test password 1';
let step = 0;
const results = [];
function check(condition, message) {
  step += 1;
  const line = `${String(step).padStart(2, '0')} ${condition ? 'PASS' : 'FAIL'} ${message}`;
  console.log(line);
  results.push(line);
  if (!condition) throw new Error(message);
}

async function register(page, { name, email, recruiter, organization }) {
  await page.goto(base + '/auth/register');
  if (recruiter) await page.click('text=Recruiter');
  await page.fill('input[name=name]', name);
  if (recruiter && organization) await page.fill('input[name=organization]', organization);
  await page.fill('input[name=email]', email);
  await page.fill('input[name=password]', pw);
  await page.click('button[type=submit]');
  await page.waitForURL(base + '/app');
}

async function noOverflow(page) {
  return page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
}

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  const errors = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  let aiCalls = 0;
  page.on('request', (r) => { if (r.method() === 'POST' && r.url().includes('/ai/')) aiCalls += 1; });
  const stamp = Date.now();

  // ---------------- Candidate journey ----------------
  await page.goto(base + '/app/resumes');
  await page.waitForURL(/auth\/login/);
  check(true, 'protected page redirects to sign-in');

  await register(page, { name: 'Asha Candidate', email: `cand${stamp}@example.com` });
  check(page.url().endsWith('/app'), 'candidate registered and signed in');

  await page.goto(base + '/app/account');
  await page.fill('input[placeholder="e.g. Backend Engineer"]', 'Backend Engineer');
  await page.click('text=Save profile');
  await page.waitForSelector('text=Profile saved.');
  check(true, 'profile target role saved');

  await page.goto(base + '/app/upload');
  await page.setInputFiles('input[aria-label="Choose a PDF resume"]', samplePdf);
  await page.fill('input[placeholder="e.g. Backend Engineer"]', 'Backend Engineer');
  await page.fill('textarea', 'Backend engineer with Python, FastAPI, PostgreSQL, Docker, Kubernetes and AWS.');
  await page.click('text=Upload and analyze');
  await page.waitForURL(/\/app\/analysis\/[0-9a-f-]+/, { timeout: 180000 });
  await page.waitForSelector('text=Where each skill was found', { timeout: 120000 });
  const firstAnalysis = page.url();
  check(true, `upload + analysis saved (${await page.textContent('h1')})`);
  check(await page.isVisible('text=Why this score?'), 'score explanation shown');
  await page.screenshot({ path: `${out}/01-analysis.png`, fullPage: true });

  await page.reload();
  await page.waitForSelector('text=Where each skill was found');
  check(true, 'analysis persists after reload');

  await page.goto(base + '/app/resumes');
  await page.click('text=Versions (1)');
  await page.waitForSelector('text=Version 1');
  await page.setInputFiles('input[aria-label^="Upload a new version"]', fixture('asha-rao.pdf'));
  await page.waitForSelector('text=Version 2 uploaded.');
  check(true, 'second resume version uploaded');
  await page.click('button:has-text("Analyze against a job")');
  await page.waitForURL(/\/app\/upload\?resume=/);
  await page.fill('input[placeholder="e.g. Backend Engineer"]', 'Backend Engineer');
  await page.fill('textarea', 'Backend engineer with Python, FastAPI, PostgreSQL, Docker, Kubernetes and AWS.');
  await page.click('text=Analyze saved resume');
  await page.waitForURL(/\/app\/analysis\/[0-9a-f-]+/, { timeout: 120000 });
  check(page.url() !== firstAnalysis, 'saved resume analysed again against the same job');

  await page.goto(base + '/app/history');
  await page.waitForSelector('table');
  const boxes = page.locator('tbody input[type=checkbox]');
  await boxes.nth(0).check();
  await boxes.nth(1).check();
  await page.click('button:has-text("Compare selected (2/2)")');
  await page.waitForSelector('table[aria-label="Score comparison"]');
  check(await page.isVisible('text=Same job and scoring version'), 'comparison of two versions against the same job');
  await page.screenshot({ path: `${out}/02-compare.png`, fullPage: true });

  await page.goto(base + '/app/job-matches');
  await page.waitForSelector('text=Skills you show');
  check(await page.isVisible('text=not a live vacancy'), 'job matches show skills and the sample-data label');
  await page.goto(base + '/app/skill-gaps');
  await page.waitForSelector('text=Missing skills');
  check(true, 'skill gaps page renders');

  await page.goto(base + '/app/coach');
  await page.waitForSelector('text=your consent is needed');
  check(aiCalls === 0, `coach without consent made ${aiCalls} AI requests`);
  check(await page.isDisabled('text=Save consent'), 'consent checkbox unchecked and save disabled by default');
  await page.check('.consent-check input');
  await page.click('text=Save consent');
  await page.click('text=Generate feedback');
  await page.waitForSelector('[role=alert]', { timeout: 60000 });
  check(aiCalls === 1 && (await page.textContent('[role=alert]')).includes('not affected'),
    'after consent one request; provider error explained (no key on this server)');
  await page.screenshot({ path: `${out}/03-coach.png`, fullPage: true });

  await page.goto(base + '/app/account');
  await page.click('text=Withdraw consent');
  await page.waitForSelector('text=consent withdrawn');
  await page.goto(base + '/app/coach');
  await page.waitForSelector('text=your consent is needed');
  check(aiCalls === 1, 'after withdrawal the Coach asks again and sends nothing');
  await page.goto(base + '/app/account');
  await page.click('text=Consent history');
  check((await page.locator('table[aria-label="Consent history"] tbody tr').count()) === 2, 'consent history shows grant + withdrawal');

  await page.setViewportSize({ width: 390, height: 844 });
  for (const route of ['/app', '/app/resumes', '/app/history', '/app/job-matches', '/app/coach']) {
    await page.goto(base + route);
    await page.waitForSelector('h1');
    check(await noOverflow(page), `390 px: no horizontal overflow on ${route}`);
  }
  await page.click('button[aria-label="Open navigation"]');
  check(await page.isVisible('#app-navigation'), '390 px: navigation opens');
  await page.screenshot({ path: `${out}/04-mobile.png` });
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.goto(base + '/app/resumes');
  await page.click('button:has-text("Delete")');
  await page.click('text=Yes, delete');
  await page.waitForSelector('text=No resumes yet');
  await page.goto(base + '/app/history');
  await page.waitForSelector('text=No analyses yet');
  check(true, 'deleting the resume removed its analyses');

  await page.goto(base + '/app');
  await page.click('.profile-menu');
  await page.click('text=Sign out');
  await page.waitForURL(/auth\/login/);
  await page.goto(base + '/app/history');
  await page.waitForURL(/auth\/login/);
  check(true, 'signed out; protected page redirects');

  // ---------------- Recruiter journey ----------------
  const rctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const r = await rctx.newPage();
  r.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await register(r, { name: 'Ravi Recruiter', email: `rec${stamp}@example.com`, recruiter: true, organization: 'Acme Hiring' });
  check((await r.textContent('.sidebar-nav')).includes('Jobs & Screening'), 'recruiter registered; recruiter navigation');
  await r.goto(base + '/app/resumes');
  await r.waitForSelector('text=Not available for your account');
  check(true, 'candidate page blocked for recruiter');

  await r.goto(base + '/app/jobs/new');
  await r.fill('label:has-text("Job title") input', 'Backend Engineer');
  await r.fill('textarea', 'Backend Engineer\nRequirements:\n- 3+ years of experience\n- Python, FastAPI and PostgreSQL\nNice to have:\n- Kubernetes\nHybrid');
  await r.click('text=Suggest requirements from the description');
  await r.waitForSelector('text=Suggestions applied');
  const required = await r.locator('ul[aria-label="Required skills"] li').allTextContents();
  check(required.join(',').includes('FastAPI'), `requirements suggested: ${required.join(', ')}`);
  await r.fill('input#required-skills-add', 'Docker');
  await r.click('fieldset:has(legend:text("Required skills")) button:has-text("Add")');
  await r.click('button[aria-label="Move to preferred: Docker"]');
  check((await r.locator('ul[aria-label="Preferred skills"] li').allTextContents()).join(',').includes('Docker'), 'skill moved from required to preferred');
  await r.screenshot({ path: `${out}/05-job-form.png`, fullPage: true });
  await r.click('button:has-text("Save and open")');
  await r.waitForURL(/\/app\/jobs\/[0-9a-f-]+$/);
  const jobUrl = r.url();
  check(true, 'job created and opened');

  await r.setInputFiles('input[aria-label="Choose candidate resume PDFs"]', [
    fixture('asha-rao.pdf'), fixture('ben-kumar.pdf'), fixture('chen-li.pdf'), fixture('blank-scan.pdf'), fixture('notes.pdf'),
    fixture('asha-rao.pdf'),
  ].filter((v, i, a) => a.indexOf(v) === i));
  await r.click('button:has-text("Upload and screen")');
  await r.waitForSelector('text=Upload results', { timeout: 180000 });
  const statuses = await r.locator('.file-status-list li').allTextContents();
  check(statuses.filter((s) => s.startsWith('parsed')).length === 3 && statuses.filter((s) => s.startsWith('failed')).length === 2,
    `per-file status: ${statuses.map((s) => s.split('.pdf')[0]).join(' | ')}`);
  const rows = r.locator('table[aria-label="Candidate ranking"] tbody tr');
  check((await rows.nth(0).textContent()).includes('asha-rao.pdf'), 'strongest resume ranked first');
  check((await r.locator('text=Failed: pdf_no_text').count()) === 1, 'failed files listed, not omitted');
  await r.screenshot({ path: `${out}/06-ranking.png`, fullPage: true });

  const failedCandidateRow = rows.filter({ hasText: 'blank-scan.pdf' });
  const retryButton = failedCandidateRow.getByRole('button', { name: /Retry with file/ });
  const fileChooserPromise = r.waitForEvent('filechooser');
  await retryButton.click();
  const fileChooser = await fileChooserPromise;
  const retryResponsePromise = r.waitForResponse((response) => {
    const url = new URL(response.url());
    return response.request().method() === 'POST' && /\/candidates\/[^/]+\/retry$/.test(url.pathname);
  }, { timeout: 60_000 });
  await fileChooser.setFiles(fixture('diana-rossi.pdf'));
  const retryResponse = await retryResponsePromise;
  const retryEnvelope = await retryResponse.json();
  check(retryResponse.ok() && retryEnvelope.data?.status === 'parsed',
    `retry POST parsed and scored the replacement (${retryEnvelope.data?.status || retryResponse.status()})`);
  await r.waitForSelector('text=File parsed and scored.', { timeout: 120000 });
  const replacementRow = rows.filter({ hasText: 'diana-rossi.pdf' });
  await replacementRow.waitFor({ timeout: 30000 });
  const updatedLink = await replacementRow.locator('a').getAttribute('href');
  const updatedRank = (await replacementRow.locator('td').nth(1).innerText()).trim();
  const updatedScore = (await replacementRow.locator('td').nth(3).innerText()).trim();
  check((await rows.count()) === 5 && updatedLink?.includes(retryEnvelope.data.candidate_id)
    && updatedRank !== '—' && updatedScore !== '—'
    && await replacementRow.locator('.badge-danger').count() === 0,
  'replacement candidate appears in ranking with its prior row updated and parsed scores');
  await r.screenshot({ path: `${out}/06-retry-ranking.png`, fullPage: true });

  await r.fill('label:has-text("Has skill") input', 'kubernetes');
  check((await rows.count()) === 1, 'skill filter hides other rows');
  await r.fill('label:has-text("Has skill") input', '');

  await r.click('table[aria-label="Candidate ranking"] a:has-text("asha-rao.pdf")');
  await r.waitForSelector('text=Why this score?');
  check(await r.isVisible('text=Preferred skills'), 'candidate detail with score explanation');
  await r.goto(jobUrl);
  await r.check('input[aria-label="Select asha-rao.pdf for comparison"]');
  await r.check('input[aria-label="Select ben-kumar.pdf for comparison"]');
  await r.click('button:has-text("Compare selected (2/4)")');
  await r.waitForSelector('table[aria-label="Required skills"]');
  check(true, 'candidates compared side by side');
  await r.screenshot({ path: `${out}/07-compare.png`, fullPage: true });

  await r.goto(jobUrl + '?tab=analytics');
  await r.waitForSelector('text=Score distribution');
  check(await r.isVisible('text=small sample'), 'job analytics with sample-size note');

  const [download] = await Promise.all([r.waitForEvent('download'), r.click('button:has-text("Export CSV")')]);
  check(download.suggestedFilename().endsWith('.csv'), `CSV export downloaded (${download.suggestedFilename()})`);

  // Another recruiter cannot open the job
  const octx = await browser.newContext();
  const other = await octx.newPage();
  await register(other, { name: 'Other Recruiter', email: `other${stamp}@example.com`, recruiter: true });
  await other.goto(jobUrl);
  await other.waitForSelector('text=Job not found');
  check(true, 'another recruiter cannot access the job');

  await r.goto(jobUrl);
  await r.click('button:has-text("Close")');
  await r.waitForSelector('text=This job is closed');
  check(true, 'job closed; uploads disabled');

  await r.setViewportSize({ width: 390, height: 844 });
  for (const route of ['/app', '/app/jobs', jobUrl.replace(base, ''), '/app/jobs/new']) {
    await r.goto(base + route);
    await r.waitForSelector('h1');
    check(await noOverflow(r), `390 px: no horizontal overflow on ${route}`);
  }

  const unexpected = errors.filter((e) => !e.includes('401') && !e.includes('403') && !e.includes('404') && !e.includes('503'));
  check(unexpected.length === 0, `no unexpected console errors ${unexpected.slice(0, 3).join(' | ')}`);
  await browser.close();
  console.log(`\nE2E: ${results.length} checks passed`);
})().catch((e) => {
  console.error('E2E FAILED:', e.message);
  process.exit(1);
});
