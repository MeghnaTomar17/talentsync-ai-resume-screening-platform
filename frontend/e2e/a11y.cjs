/**
 * Accessibility and keyboard audit (spec Phase 7) against a running stack.
 *
 * Prerequisites as for journey.cjs (backend on :8000 with a migrated
 * database, `npm run dev` on :5173), then from the frontend folder:
 *   npm install --no-save --package-lock=false playwright@1.52.0 axe-core@4.10.3 && npx playwright install chromium
 *   node e2e/a11y.cjs
 *
 * Creates a candidate (one resume + one analysis) and a recruiter (one job
 * with two synthetic candidates) through the API, then for every page:
 *   - runs axe-core (WCAG 2.0/2.1/2.2 A and AA rules) and fails on any violation;
 *   - checks the page has one <h1> and a <main> landmark.
 * A few pages are also checked in the dark theme and at 390 px width.
 * Keyboard: the skip link is the first Tab stop and moves focus to <main>;
 * focus is visible on interactive elements.
 * Exits with code 1 when any check fails.
 */
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const base = process.env.E2E_BASE_URL || 'http://localhost:5173';
const api = process.env.E2E_API_URL || 'http://localhost:8000';
const axeSource = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const fixture = (name) => path.resolve(__dirname, 'fixtures', name);
const H = { 'X-Requested-With': 'XMLHttpRequest' };
const pw = 'a long test password 1';
const failures = [];
let checks = 0;
let auditedPages = 0;
let axeViolations = 0;
let affectedNodes = 0;

function report(ok, message) {
  checks += 1;
  console.log(`${ok ? 'PASS' : 'FAIL'} ${message}`);
  if (!ok) failures.push(message);
}

async function json(response) {
  if (!response.ok()) throw new Error(`${response.url()} -> ${response.status()} ${await response.text()}`);
  return (await response.json()).data;
}

async function signUp(context, role) {
  const email = `a11y-${role}-${Date.now()}@example.com`;
  await json(await context.request.post(`${api}/auth/register`, {
    headers: H,
    data: { email, password: pw, display_name: `A11y ${role}`, role, organization: role === 'recruiter' ? 'Example Org' : undefined },
  }));
}

async function audit(page, url, label) {
  auditedPages += 1;
  await page.goto(base + url);
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(300);
  await page.addScriptTag({ content: axeSource });
  const result = await page.evaluate(async () => {
    // eslint-disable-next-line no-undef
    const r = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22a', 'wcag22aa'] } });
    return r.violations.map((v) => ({
      id: v.id,
      impact: v.impact,
      help: v.help,
      nodes: v.nodes.map((n) => ({
        target: n.target,
        html: n.html,
        failureSummary: n.failureSummary,
        checks: [...n.any, ...n.all, ...n.none].map((check) => ({ id: check.id, message: check.message, data: check.data })),
      })),
    }));
  });
  const structure = await page.evaluate(() => ({
    h1: document.querySelectorAll('h1').length,
    main: document.querySelectorAll('main').length,
  }));
  axeViolations += result.length;
  affectedNodes += result.reduce((count, violation) => count + violation.nodes.length, 0);
  report(result.length === 0, `${label} (${url}): axe ${result.length ? JSON.stringify(result) : 'no violations'}`);
  report(structure.h1 === 1 && structure.main === 1, `${label}: one <h1> (${structure.h1}) and one <main> (${structure.main})`);
}

async function keyboard(page, url, label) {
  await page.goto(base + url);
  await page.waitForLoadState('networkidle');
  await page.keyboard.press('Tab');
  const first = await page.evaluate(() => ({
    text: document.activeElement?.textContent?.trim(), href: document.activeElement?.getAttribute('href'),
  }));
  const skip = /skip/i.test(first.text || '');
  report(skip, `${label}: first Tab stop is the skip link (${JSON.stringify(first)})`);
  if (skip) {
    await page.keyboard.press('Enter');
    const inMain = await page.evaluate(() => !!document.activeElement?.closest('main') || document.activeElement?.tagName === 'MAIN');
    report(inMain, `${label}: skip link moves focus into <main>`);
  }
  // Restart at the document start so this sweep measures ordinary keyboard navigation,
  // independently of the skip-link activation performed above.
  await page.goto(base + url);
  await page.waitForLoadState('networkidle');
  // Check actual keyboard tab stops instead of assigning focus programmatically.
  const missing = [];
  let checked = 0;
  for (let i = 0; i < 25; i += 1) {
    await page.keyboard.press('Tab');
    const focused = await page.evaluate(() => {
      const el = document.activeElement;
      if (!el || el === document.body) return { done: true };
      const style = getComputedStyle(el);
      const outlineColor = style.outlineColor;
      const outlineVisible = style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) >= 2
        && !/rgba?\([^)]*,\s*0\s*\)$/.test(outlineColor) && outlineColor !== 'transparent';
      const matchingFocusRules = [...document.styleSheets].flatMap((sheet) => {
        try { return [...sheet.cssRules]; } catch { return []; }
      }).filter((rule) => rule.selectorText && /focus/i.test(rule.selectorText)).filter((rule) => {
        try { return el.matches(rule.selectorText); } catch { return false; }
      }).map((rule) => ({ selector: rule.selectorText, outline: rule.style.outline, outlineWidth: rule.style.getPropertyValue('outline-width') }));
      return {
        done: false,
        visible: outlineVisible,
        target: `${el.outerHTML.slice(0, 120)} [outline: ${style.outlineStyle} ${style.outlineWidth} ${outlineColor}; focus=${el.matches(':focus')}; focusVisible=${el.matches(':focus-visible')}; inLanding=${Boolean(el.closest('.ts'))}; matchedRules=${JSON.stringify(matchingFocusRules)}]`,
      };
    });
    if (focused.done) break;
    checked += 1;
    if (!focused.visible) missing.push(focused.target);
  }
  report(checked > 0 && missing.length === 0,
    `${label}: visible focus indicator on ${checked} keyboard stops${missing.length ? ` (${JSON.stringify(missing)})` : ''}`);
}

(async () => {
  const browser = await chromium.launch();

  // Public pages
  const anon = await browser.newContext();
  const pub = await anon.newPage();
  for (const [url, label] of [['/', 'Landing'], ['/auth/login', 'Sign in'], ['/auth/register', 'Register'], ['/auth/forgot-password', 'Forgot password']]) {
    await audit(pub, url, label);
  }
  await keyboard(pub, '/', 'Landing');
  await keyboard(pub, '/auth/login', 'Sign in');

  // Candidate
  const cand = await browser.newContext();
  await signUp(cand, 'candidate');
  const resume = await json(await cand.request.post(`${api}/resumes`, {
    headers: H, multipart: { file: { name: 'asha-rao.pdf', mimeType: 'application/pdf', buffer: fs.readFileSync(fixture('asha-rao.pdf')) } },
  }));
  const analysis = await json(await cand.request.post(`${api}/analyses`, { headers: H, data: { resume_id: resume.id } }));
  const cp = await cand.newPage();
  for (const [url, label] of [
    ['/app', 'Candidate dashboard'], ['/app/upload', 'Upload'], ['/app/resumes', 'My resumes'],
    ['/app/history', 'Analysis history'], [`/app/analysis/${analysis.id}`, 'Analysis'], ['/app/job-matches', 'Job matches'],
    ['/app/skill-gaps', 'Skill gaps'], ['/app/compare', 'Compare analyses'], ['/app/coach', 'Coach'],
    ['/app/roadmap', 'Roadmap'], ['/app/account', 'Account (candidate)'],
  ]) {
    await audit(cp, url, label);
  }
  await keyboard(cp, '/app', 'Candidate dashboard');
  await cp.setViewportSize({ width: 390, height: 844 });
  await audit(cp, '/app', 'Candidate dashboard 390 px');
  await cp.setViewportSize({ width: 1280, height: 800 });
  // Dark theme (the theme toggle stores its choice in localStorage)
  await cp.evaluate(() => localStorage.setItem('theme', 'dark'));
  for (const [url, label] of [['/app', 'Dashboard (dark)'], [`/app/analysis/${analysis.id}`, 'Analysis (dark)'], ['/app/account', 'Account (dark)']]) {
    await audit(cp, url, label);
  }
  await cp.evaluate(() => localStorage.setItem('theme', 'light'));

  // Recruiter
  const rec = await browser.newContext();
  await signUp(rec, 'recruiter');
  const job = await json(await rec.request.post(`${api}/jobs`, {
    headers: H,
    data: { title: 'Backend Engineer', status: 'open', description: 'Build Python APIs with FastAPI and PostgreSQL.',
            required_skills: ['Python', 'FastAPI'], preferred_skills: ['Docker'] },
  }));
  const batch = await json(await rec.request.post(`${api}/jobs/${job.id}/candidates`, {
    headers: H,
    multipart: {
      files: { name: 'ben-kumar.pdf', mimeType: 'application/pdf', buffer: fs.readFileSync(fixture('ben-kumar.pdf')) },
    },
  }));
  await json(await rec.request.post(`${api}/jobs/${job.id}/candidates`, {
    headers: H,
    multipart: { files: { name: 'chen-li.pdf', mimeType: 'application/pdf', buffer: fs.readFileSync(fixture('chen-li.pdf')) } },
  }));
  const candidates = await json(await rec.request.get(`${api}/jobs/${job.id}/candidates`));
  const list = candidates.candidates || candidates.items || candidates;
  const first = (batch.results || batch.files || [])[0] || {};
  const candidateId = first.candidate_id || first.id || (Array.isArray(list) ? list[0].id : undefined);
  const ids = Array.isArray(list) ? list.map((c) => c.id).slice(0, 2) : [];
  const rp = await rec.newPage();
  for (const [url, label] of [
    ['/app', 'Recruiter dashboard'], ['/app/jobs', 'Jobs'], ['/app/jobs/new', 'New job'],
    [`/app/jobs/${job.id}`, 'Job detail'], [`/app/jobs/${job.id}/edit`, 'Edit job'],
    [`/app/jobs/${job.id}/candidates/${candidateId}`, 'Candidate detail'],
    [`/app/jobs/${job.id}/compare?ids=${ids.join(',')}`, 'Compare candidates'],
    ['/app/screenings', 'Screening history'], ['/app/account', 'Account (recruiter)'],
  ]) {
    await audit(rp, url, label);
  }
  await keyboard(rp, `/app/jobs/${job.id}`, 'Job detail');

  await browser.close();
  console.log(`\nA11Y: ${checks} checks; ${auditedPages} pages; ${axeViolations} axe rule violations affecting ${affectedNodes} nodes; ${failures.length} failed checks`);
  process.exit(failures.length ? 1 : 0);
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
