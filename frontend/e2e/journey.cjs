/**
 * Manual end-to-end journey (candidate + recruiter) against a running stack.
 *
 * Prerequisites: backend on http://localhost:8000 with a migrated database,
 * frontend dev server on http://localhost:5173 (npm run dev), then:
 *   npm install --no-save playwright && npx playwright install chromium
 *   node e2e/journey.cjs
 * Without GEMINI_API_KEY the Coach step is expected to show "Feedback unavailable".
 * Screenshots are written to E2E_OUT (default: the system temp folder).
 */
const { chromium } = require('playwright');
(async () => {
const out = process.env.E2E_OUT || require('os').tmpdir();
const base = process.env.E2E_BASE_URL || 'http://localhost:5173';
const samplePdf = require('path').resolve(__dirname, '../../sample_resume/sample.pdf');
const log = (...a) => console.log(...a);
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await ctx.newPage();
const errors = [];
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
const email = `cand${Date.now()}@example.com`;
const pw = 'a long test password 1';

// protected route redirects
await page.goto(base + '/app/resumes');
await page.waitForURL(/auth\/login/); log('1 redirect to login:', page.url());

// register candidate
await page.goto(base + '/auth/register');
await page.fill('input[name=name]', 'Asha Candidate');
await page.fill('input[name=email]', email);
await page.fill('input[name=password]', pw);
await page.click('button[type=submit]');
await page.waitForURL(base + '/app'); log('2 registered, at', page.url());
await page.screenshot({ path: `${out}/01-overview.png` });

// upload + analyze
await page.goto(base + '/app/upload');
await page.setInputFiles('input[type=file]', samplePdf);
await page.click('text=Upload and analyze');
await page.waitForURL(/\/app\/analysis\/[0-9a-f-]+/, { timeout: 120000 });
await page.waitForSelector('text=Where each skill was found', { timeout: 60000 });
log('3 analysis page:', page.url(), '| heading:', await page.textContent('h1'));
await page.screenshot({ path: `${out}/02-analysis.png`, fullPage: true });

// persistence across reload
await page.reload(); await page.waitForSelector('text=Where each skill was found');
log('4 analysis persisted after reload');

// history
await page.goto(base + '/app/history'); await page.waitForSelector('table');
log('5 history rows:', await page.locator('tbody tr').count());

// coach: consent required, no auto call
let aiCalls = 0;
page.on('request', r => { if (r.url().includes('/ai/')) aiCalls++; });
await page.goto(base + '/app/coach'); await page.waitForSelector('text=your consent is needed');
log('6 coach shows consent, AI calls so far:', aiCalls, '| save disabled:', await page.isDisabled('text=Save consent'));
await page.check('.consent-check input');
await page.click('text=Save consent');
await page.waitForSelector('text=Generate feedback');
await page.click('text=Generate feedback');
await page.waitForSelector('text=Feedback unavailable', { timeout: 60000 });
log('7 after consent, AI call made:', aiCalls, '| error shown (no key):', await page.textContent('.empty-state p'));
await page.screenshot({ path: `${out}/03-coach.png`, fullPage: true });

// withdraw in account
await page.goto(base + '/app/account'); await page.waitForSelector('text=Withdraw consent');
await page.click('text=Withdraw consent'); await page.waitForTimeout(800);
log('8 consent withdrawn; withdraw buttons left:', await page.locator('text=Withdraw consent').count());

// resumes: delete
await page.goto(base + '/app/resumes'); await page.waitForSelector('text=Resume library');
await page.click('button:has-text("Delete")'); await page.click('text=Yes, delete');
await page.waitForSelector('text=No resumes yet');
await page.goto(base + '/app/history'); await page.waitForSelector('text=No analyses yet');
log('9 resume deleted, history empty');

// mobile layout
await page.setViewportSize({ width: 390, height: 844 });
await page.goto(base + '/app/upload');
const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
await page.click('button[aria-label="Open navigation"]');
const navVisible = await page.isVisible('#app-navigation');
await page.screenshot({ path: `${out}/04-mobile-nav.png` });
log('10 mobile: horizontal overflow =', overflow, '| nav opens =', navVisible);
await page.setViewportSize({ width: 1440, height: 900 });

// sign out
await page.goto(base + '/app');
await page.click('.profile-menu'); await page.click('text=Sign out');
await page.waitForURL(/auth\/login/);
await page.goto(base + '/app/history'); await page.waitForURL(/auth\/login/);
log('11 signed out; protected page redirects:', page.url());

// recruiter
const r = await ctx.newPage();
await r.goto(base + '/auth/register');
await r.click('text=Recruiter');
await r.fill('input[name=name]', 'Ravi Recruiter');
await r.fill('input[name=email]', `rec${Date.now()}@example.com`);
await r.fill('input[name=password]', pw);
await r.click('button[type=submit]'); await r.waitForURL(base + '/app');
const navText = await r.textContent('.sidebar-nav');
await r.goto(base + '/app/resumes'); await r.waitForSelector('text=Not available for your account');
await r.goto(base + '/app/ranking'); await r.waitForSelector('h1');
await r.screenshot({ path: `${out}/05-recruiter-ranking.png` });
log('12 recruiter nav:', navText, '| candidate page blocked, ranking heading:', await r.textContent('h1'));
log('console errors:', errors.filter(e => !e.includes('401')).slice(0, 5));
await browser.close();
})().catch(e => { console.error('E2E FAILED:', e.message); process.exit(1); });
