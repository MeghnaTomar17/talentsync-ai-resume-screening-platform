import { Link } from 'react-router-dom';

export function PrivacyNoticePage() {
  return (
    <main className="privacy-page" id="main-content">
      <p><Link to="/">TalentSync AI</Link></p>
      <h1>Privacy notice</h1>
      <p className="privacy-lead">
        This notice describes the information TalentSync handles when you use resume analysis or recruiter screening.
        The deployment operator must confirm hosting locations, contact details, and applicable legal terms before inviting users.
      </p>

      <section aria-labelledby="privacy-data">
        <h2 id="privacy-data">Information processed</h2>
        <p>Account details include your email address, display name, account role, and (for recruiters) optional organization information. Candidate uploads and recruiter screening may process resume PDFs, filenames, extracted text, skills, analysis results, and job descriptions. The service also stores sign-in sessions, consent choices, and limited audit events such as uploads, saved analyses, job creation, and screening outcomes.</p>
      </section>

      <section aria-labelledby="privacy-use">
        <h2 id="privacy-use">How it is used and stored</h2>
        <p>Resume parsing, skill extraction, matching, and screening run through the TalentSync backend. Account data and results are stored in the configured PostgreSQL database; resume files are stored in private server storage. Operational logs record request paths, response status, and timing, and are rotated. The service does not intentionally put resume text, passwords, or provider prompts in request logs.</p>
        <p>Account deletion removes current account records and associated stored files according to application behavior. Existing backups can retain copies until the operator securely expires or deletes them. Audit events are retained for up to the configured 365-day period; ended sessions are retained according to the configured 30-day period. Those periods can be changed by the deployment operator.</p>
      </section>

      <section aria-labelledby="privacy-ai">
        <h2 id="privacy-ai">Optional Gemini features</h2>
        <p>Gemini features are optional and should remain disabled unless the operator configures the provider and you give the separate, purpose-specific consent shown in the app. Resume Coach sends resume text with detected email addresses, phone numbers, and links removed. Career Roadmap uses role, skill, and gap information rather than the resume document. Google processes information sent to its service under its own terms; information already sent cannot be recalled by withdrawing consent. Deterministic analysis and screening do not require Gemini.</p>
      </section>

      <section aria-labelledby="privacy-measurement">
        <h2 id="privacy-measurement">Usage measurement</h2>
        <p>TalentSync does not use third-party advertising or behavioral analytics scripts. The operator may run a private, owner-only report over account and audit records to count aggregate service usage. That report is not a public endpoint and does not include names, email addresses, resume content, or individual activity. Internal, synthetic, and smoke-test accounts must be excluded before treating the counts as adoption metrics.</p>
      </section>

      <section aria-labelledby="privacy-choices">
        <h2 id="privacy-choices">Your choices and questions</h2>
        <p>You can manage Gemini consent and delete saved data through the account controls available in the app. Before public onboarding, the service operator must provide users with a verified private privacy contact and information about the hosting providers and applicable data rights. Do not send resumes or other personal information in public issue trackers.</p>
      </section>

      <p className="privacy-back"><Link to="/">Return to TalentSync</Link></p>
    </main>
  );
}
