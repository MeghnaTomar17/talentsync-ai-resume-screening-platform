
import { useRef, useState, useEffect } from 'react';
import { Link } from 'react-router-dom';

import {
  motion,
  useScroll,
  useTransform,
  useReducedMotion,
} from 'framer-motion';

import {
  ArrowRight,
  ArrowUpRight,
  Bot,
  CheckCircle2,
  FileSearch,
  Layers3,
  LineChart,
  ShieldCheck,
  Sparkles,
  ScanLine,
  Fingerprint,
  FileText,
  Menu,
  X,
  PanelsTopLeft,
  Braces,
  BrainCircuit,
  Files,
  Database,
  CloudCog,
  FlaskConical,
  Globe2,
  Search,
  BookOpen,
  TrendingUp,
} from 'lucide-react';

import './landing.css';

// ======================================================
// DATA & CONFIGURATION
// ======================================================

const features = [
  {
    title: 'Beyond keywords.',
    text: 'Discover relevant opportunities through semantic intelligence that understands the context of your experience, recognises your capabilities and connects them with suitable job profiles beyond conventional keyword matching.',
    Icon: FileSearch,
    type: 'semantic',
  },
  {
    title: 'Know where you stand.',
    text: 'Understand ATS readiness with transparent, actionable scoring.',
    Icon: ShieldCheck,
    type: 'score',
  },
  {
    title: 'Your next move, decoded.',
    text: 'AI coaching turns skill gaps into practical recommendations.',
    Icon: Bot,
    type: 'coach',
  },
  {
    title: 'Build your future.',
    text: 'Build a personalised learning roadmap aligned with your target role. Develop relevant skills through structured milestones, actionable learning recommendations and interactive progress tracking.',
    Icon: LineChart,
    type: 'roadmap',
  },
];

const steps = [
  'Upload resume',
  'Extract skills',
  'Match jobs',
  'Score ATS fit',
  'Coach growth',
];

const stepDescriptions = [
  'Upload your resume and let TalentSync transform unstructured documents into meaningful information. Intelligent PDF parsing and OCR extract your experience, qualifications and professional background, even from scanned documents.',
  'Identify technical and professional skills through an NLP-powered extraction engine covering 243 canonical skills. Intelligent normalisation recognises skill variations and connects detected capabilities to supporting evidence within your resume.',
  'Discover relevant roles beyond conventional keyword matching. Semantic embeddings and FAISS-powered vector search connect your experience with relevant job profiles based on contextual similarity and skill alignment.',
  'Understand how closely your resume aligns with a target role through explainable ATS scoring. Explore individual score components, matched skills, missing requirements and actionable insights to strengthen your application.',
  'Transform identified skill gaps into a personalised career development plan. Receive AI-powered resume feedback, role-specific learning recommendations and structured career roadmaps with interactive progress tracking.',
];

const skills = [
  'Python',
  'FastAPI',
  'Docker',
  'SQL',
];

const stack = [
  'React',
  'TypeScript',
  'Vite',
  'React Router',
  'TanStack Query',
  'Axios',
  'Recharts',
  'Python',
  'FastAPI',
  'Pydantic',
  'PostgreSQL',
  'SQLAlchemy',
  'Alembic',
  'PyTorch',
  'Sentence Transformers',
  'FAISS',
  'scikit-learn',
  'NLTK',
  'PyMuPDF',
  'pdfplumber',
  'pypdf',
  'EasyOCR',
  'Google Gemini',
  'OAuth 2.0',
  'OpenID Connect',
  'Authlib',
  'Docker',
  'Docker Compose',
  'Microsoft Azure',
  'Vercel',
  'Neon',
  'Caddy',
  'Cloudflare',
  'pytest',
  'Vitest',
  'React Testing Library',
  'Playwright',
  'axe',
  'GitHub Actions',
];

const technologyGroups = [
  {
    title: 'Frontend',
    Icon: PanelsTopLeft,
    items: [
      { name: 'React'},
      { name: 'TypeScript' },
      { name: 'Vite' },
      { name: 'React Router' },
      { name: 'TanStack Query' },
      { name: 'Axios' },
      { name: 'Recharts' },
    ],
  },
  {
    title: 'Backend & APIs',
    Icon: Braces,
    items: [
      { name: 'Python' },
      { name: 'FastAPI' },
      { name: 'Pydantic' },
      { name: 'Authlib' },
    ],
  },
  {
    title: 'AI & Machine Learning',
    Icon: BrainCircuit,
    items: [
      { name: 'PyTorch' },
      { name: 'Sentence Transformers' },
      { name: 'FAISS' },
      { name: 'scikit-learn' },
      { name: 'Google Gemini' },
      { name: 'google-genai SDK' },
    ],
  },
  {
    title: 'Document Intelligence',
    Icon: Files,
    items: [
      { name: 'NLTK' },
      { name: 'Skill vocabulary' },
      { name: 'PyMuPDF' },
      { name: 'pdfplumber' },
      { name: 'pypdf' },
      { name: 'EasyOCR' },
    ],
  },
  {
    title: 'Database & Security',
    Icon: Database,
    items: [
      { name: 'PostgreSQL' },
      { name: 'SQLAlchemy' },
      { name: 'Alembic' },
      { name: 'OAuth 2.0' },
      { name: 'OpenID Connect' },
      { name: 'Private PDF storage' },
    ],
  },
  {
    title: 'Cloud & DevOps',
    Icon: CloudCog,
    items: [
      { name: 'Docker' },
      { name: 'Docker Compose' },
      { name: 'Microsoft Azure' },
      { name: 'Vercel' },
      { name: 'Neon' },
      { name: 'Caddy' },
      { name: 'Cloudflare' },
    ],
  },
  {
    title: 'Testing & CI',
    Icon: FlaskConical,
    items: [
      { name: 'pytest' },
      { name: 'Vitest' },
      { name: 'React Testing Library' },
      { name: 'Playwright' },
      { name: 'axe' },
      { name: 'GitHub Actions' },
    ],
  },
];

// ======================================================
// LANDING PAGE
// ======================================================

export function LandingPage() {
  const root = useRef<HTMLElement>(null);

  const reduce = useReducedMotion();

  const [active, setActive] = useState(0);
  const [menu, setMenu] = useState(false);

  const { scrollYProgress } = useScroll();

  const drift = useTransform(
    scrollYProgress,
    [0, 0.4],
    [0, -100]
  );

  // Automatically animate workflow stages

  useEffect(() => {
    if (reduce) return;

    const timer = window.setInterval(() => {
      setActive((previous) => {
        return (previous + 1) % steps.length;
      });
    }, 2200);

    return () => window.clearInterval(timer);
  }, [reduce]);

  // Scroll-triggered section animations

  const reveal = {
    initial: {
      opacity: 0,
      y: reduce ? 0 : 32,
    },
    whileInView: {
      opacity: 1,
      y: 0,
    },
    viewport: {
      once: true,
      amount: 0.15,
    },
    transition: {
      duration: reduce ? 0 : 0.7,
    },
  };

  // Hero animation variants

  const heroContainer = {
    hidden: {},
    show: {
      transition: {
        staggerChildren: reduce ? 0 : 0.15,
      },
    },
  };

  const heroItem = {
    hidden: {
      opacity: 0,
      y: reduce ? 0 : 24,
    },
    show: {
      opacity: 1,
      y: 0,
      transition: {
        duration: reduce ? 0 : 0.8,
      },
    },
  };

  return (
    <main
      ref={root}
      id="main-content"
      tabIndex={-1}
      className="ts"
      onPointerMove={(event) => {
        const rect = root.current?.getBoundingClientRect();

        if (rect && !reduce) {
          root.current?.style.setProperty(
            '--mx',
            `${event.clientX - rect.left}px`
          );

          root.current?.style.setProperty(
            '--my',
            `${event.clientY - rect.top}px`
          );
        }
      }}
    >
      {/* ================================================
          SCROLL PROGRESS INDICATOR
      ================================================ */}

      <motion.div
        className="ts-progress"
        style={{ scaleX: scrollYProgress }}
      />

      {/* ================================================
          FLOATING NAVIGATION
      ================================================ */}

      <nav
        className="ts-nav"
        aria-label="Product navigation"
      >
        <a className="ts-brand" href="#ts-top">
          <img className="ts-brand-image" src="/brand/talentsync-neon-wordmark.png" alt="TalentSync AI" />
        </a>

        <button
          className="ts-menu"
          aria-label="Toggle navigation"
          aria-expanded={menu}
          onClick={() => setMenu(!menu)}
        >
          {menu ? <X /> : <Menu />}
        </button>

        <div
          className={`ts-navlinks ${menu ? 'open' : ''}`}
          onClick={() => setMenu(false)}
        >
          <a href="#ts-features">
            Product
          </a>

          <a href="#ts-workflow">
            How it works
          </a>

          <a href="#ts-stack">
            Technology
          </a>

          <Link
            className="ts-navcta"
            to="/auth/register"
          >
            Get started

            <ArrowUpRight size={15} />
          </Link>
        </div>
      </nav>

      {/* ================================================
          CINEMATIC HERO SECTION
      ================================================ */}

      <section
        className="ts-hero"
        id="ts-top"
      >
        {/* Animated background elements */}

        <div
          className="ts-aurora"
          aria-hidden="true"
        />

        <div
          className="ts-grid"
          aria-hidden="true"
        />

        {/* Hero typography */}

        <motion.div
          className="ts-hero-copy"
          initial="hidden"
          animate="show"
          variants={heroContainer}
        >
          <motion.div variants={heroItem}>
            <span className="ts-pill">
              <Sparkles size={14} />

              THE INTELLIGENCE BEHIND YOUR NEXT MOVE
            </span>
          </motion.div>

          <motion.div variants={heroItem}>
            <h1>
              Potential,
              <br />

              <em>decoded.</em>
            </h1>
          </motion.div>

          <motion.div variants={heroItem}>
            <p>
              Meet the AI workspace that transforms
              resumes into meaningful hiring signals,
              smarter matches and clearer career paths.
            </p>
          </motion.div>

          <motion.div variants={heroItem}>
            <div className="ts-actions">
              <Link
                className="ts-primary"
                to="/app/upload"
              >
                Analyze a resume

                <ArrowRight size={19} />
              </Link>

              <a
                className="ts-secondary"
                href="#ts-workflow"
              >
                Explore the experience

                <ArrowUpRight size={17} />
              </a>
            </div>
          </motion.div>
        </motion.div>

        {/* ==============================================
            ANIMATED PRODUCT DASHBOARD
        ============================================== */}

        <motion.div
          className="ts-preview-wrap"
          style={{
            y: reduce ? 0 : drift,
          }}
          initial={{
            opacity: 0,
          }}
          animate={{
            opacity: 1,
          }}
          transition={{
            duration: reduce ? 0 : 1.1,
          }}
        >
          <div className="ts-preview">

            {/* Dashboard window header */}

            <div className="ts-window">
              <span className="ts-dots">
                ● ● ●
              </span>

              <span>
                TalentSync / Intelligence workspace
              </span>

              <span className="ts-live">
                ● Demo
              </span>
            </div>

            <div className="ts-dashboard">

              {/* Dashboard sidebar */}

              <aside aria-hidden="true">
                <Layers3 />
                <FileText />
                <ScanLine />
                <LineChart />
                <Bot />
              </aside>

              {/* Dashboard main content */}

              <div className="ts-dashbody">

                <div className="ts-dashheading">
                  <div>
                    <small>
                      RESUME INTELLIGENCE
                    </small>

                    <h3>Candidate overview</h3>
                  </div>

                  <span className="ts-status">
                    <CheckCircle2 size={13} />

                    Analysis complete
                  </span>
                </div>

                <div className="ts-dashgrid">

                  {/* Animated resume scanning */}

                  <div className="ts-panel ts-resume">
                    <small>
                      01 / DOCUMENT
                    </small>

                    <FileText size={27} />

                    <strong>Resume.pdf</strong>

                    {[90, 65, 80, 45, 75, 55].map(
                      (width, index) => (
                        <i
                          key={index}
                          style={{
                            width: `${width}%`,
                          }}
                        />
                      )
                    )}

                    <div className="ts-scan" />
                  </div>

                  {/* Animated ATS score ring */}

                  <div className="ts-panel ts-score">
                    <small>
                      02 / ATS READINESS
                    </small>

                    <div className="ts-ring">
                      <svg viewBox="0 0 120 120">
                        <circle
                          cx="60"
                          cy="60"
                          r="51"
                        />

                        <motion.circle
                          cx="60"
                          cy="60"
                          r="51"
                          className="ts-ringfill"
                          initial={{
                            pathLength: 0,
                          }}
                          animate={{
                            pathLength: 0.92,
                          }}
                          transition={{
                            duration: reduce ? 0 : 2,
                            delay: reduce ? 0 : 0.5,
                          }}
                        />
                      </svg>

                      <div>
                        <strong>92</strong>
                        <small>/ 100</small>
                      </div>
                    </div>

                    <span>Strong alignment</span>
                  </div>

                  {/* Sequential skill extraction */}

                  <div className="ts-panel ts-skills">
                    <small>
                      03 / EXTRACTED SKILLS
                    </small>

                    {skills.map((skill, index) => (
                      <motion.div
                        key={skill}
                        initial={{
                          opacity: 0,
                          x: reduce ? 0 : 12,
                        }}
                        animate={{
                          opacity: 1,
                          x: 0,
                        }}
                        transition={{
                          delay: reduce
                            ? 0
                            : 1 + index * 0.18,
                        }}
                      >
                        <span>{skill}</span>

                        <CheckCircle2 size={15} />
                      </motion.div>
                    ))}
                  </div>
                </div>

                {/* AI-generated insight preview */}

                <div className="ts-insight">
                  <Sparkles size={19} />

                  <div>
                    <strong>AI insight</strong>

                    <p>
                      Strong technical alignment.
                      Explore targeted learning
                      recommendations.
                    </p>
                  </div>

                  <ArrowUpRight size={18} />
                </div>
              </div>
            </div>
          </div>

          {/* Floating intelligence cards */}

          <div className="ts-float ts-float-a">
            <Fingerprint size={20} />

            <span>
              Semantic match

              <strong>
                Meaning, not keywords
              </strong>
            </span>
          </div>

          <div className="ts-float ts-float-b">
            <CheckCircle2 size={20} />

            <span>
              Skills extracted

              <strong>4 detected</strong>
            </span>
          </div>
        </motion.div>

        <p className="ts-demo-note">
          Illustrative product preview · sample analysis data
        </p>
      </section>

      {/* ================================================
          INFINITE TECHNOLOGY MARQUEE
      ================================================ */}

      <section
        className="ts-section ts-stack"
        id="ts-stack"
      >
        <p>
          BUILT WITH A MODERN AI STACK
        </p>

        <div className="ts-marquee">
          <div>
            {[...stack, ...stack].map(
              (technology, index) => (
                <span
                  key={index}
                  aria-hidden={index >= stack.length}
                >
                  {technology}

                  <span className="ts-star">
                    ✦
                  </span>
                </span>
              )
            )}
          </div>
        </div>
      </section>

      {/* ================================================
          INTERACTIVE AI WORKFLOW
      ================================================ */}

      <motion.section
        {...reveal}
        className="ts-section"
        id="ts-workflow"
      >
        <span className="ts-kicker">
          01 / THE ENGINE
        </span>

        <h2>
          From a document.
          <br />

          <em>To a direction.</em>
        </h2>

        <p className="ts-lead">
          Five connected stages turn unstructured
          experience into actionable intelligence.
        </p>

        <div className="ts-workflow">
          {steps.map((step, index) => (
            <button
              key={step}
              onClick={() => setActive(index)}
              className={
                active === index ? 'active' : ''
              }
              aria-pressed={active === index}
            >
              <span>
                0{index + 1}
              </span>

              <strong>{step}</strong>

              <i />
            </button>
          ))}
        </div>

        {/* Dynamic workflow description */}

        <div
          className="ts-work-detail"
          aria-live={reduce ? 'polite' : 'off'}
        >
          <ScanLine size={28} />

          <div>
            <small>
              STAGE 0{active + 1}
            </small>

            <h3>{steps[active]}</h3>

            <p>
              {stepDescriptions[active]}
            </p>
          </div>
        </div>
      </motion.section>

      {/* ================================================
          INTERACTIVE BENTO FEATURE GRID
      ================================================ */}

      <motion.section
        {...reveal}
        className="ts-section"
        id="ts-features"
      >
        <span className="ts-kicker">
          02 / THE EXPERIENCE
        </span>

        <h2>
          Intelligence that
          <br />

          <em>moves you forward.</em>
        </h2>

        <div className="ts-bento">
          {features.map(
            ({ title, text, Icon, type }) => (
              <motion.article
                key={type}
                className={`ts-feature ts-${type}`}
                whileHover={
                  reduce ? {} : { y: -5 }
                }
                onPointerMove={(event) => {
                  if (reduce) return;

                  const rect =
                    event.currentTarget.getBoundingClientRect();

                  event.currentTarget.style.setProperty(
                    '--cx',
                    `${event.clientX - rect.left}px`
                  );

                  event.currentTarget.style.setProperty(
                    '--cy',
                    `${event.clientY - rect.top}px`
                  );
                }}
              >
                <Icon size={25} />

                <h3>{title}</h3>

                <p>{text}</p>

                <div
                  className="ts-feature-art"
                  aria-hidden={type !== 'semantic' && type !== 'roadmap'}
                >
                  {/* Semantic matching visualization */}

                  {type === 'semantic' && (
                    <div className="ts-match">
                      <svg className="ts-match-connectors" viewBox="0 0 600 156" preserveAspectRatio="none" aria-hidden="true">
                        <path d="M150 25 C205 25 216 78 270 78" />
                        <path d="M150 78 C205 78 216 78 270 78" />
                        <path d="M150 131 C205 131 216 78 270 78" />
                        <path d="M330 78 C384 78 395 25 450 25" />
                        <path d="M330 78 C384 78 395 78 450 78" />
                        <path d="M330 78 C384 78 395 131 450 131" />
                      </svg>
                      <div className="ts-match-skills" aria-label="Illustrative experience skills">
                        <span>Python</span>
                        <span>REST APIs</span>
                        <span>PostgreSQL</span>
                      </div>
                      <div className="ts-match-core">
                        <span className="ts-match-orb"><Sparkles size={19} aria-hidden="true" /></span>
                        <span>Semantic matching</span>
                      </div>
                      <div className="ts-match-roles" aria-label="Illustrative relevant roles">
                        <span>Backend Engineer</span>
                        <span>Python Developer</span>
                        <span>API Developer</span>
                      </div>
                      <span className="ts-match-caption">Illustrative matching example</span>
                    </div>
                  )}

                  {/* Animated analytics chart */}

                  {type === 'score' && (
                    <div className="ts-bars">
                      {[48, 65, 57, 83, 72, 94, 86].map(
                        (value, index) => (
                          <motion.i
                            key={index}
                            initial={{
                              height: 0,
                            }}
                            whileInView={{
                              height: `${value}%`,
                            }}
                            viewport={{
                              once: true,
                            }}
                            transition={{
                              duration: reduce ? 0 : 0.7,
                              delay: reduce
                                ? 0
                                : index * 0.08,
                            }}
                          />
                        )
                      )}
                    </div>
                  )}

                  {/* AI coaching conversation */}

                  {type === 'coach' && (
                    <div className="ts-chat">
                      <span>
                        What should I learn next?
                      </span>

                      <strong>
                        <Sparkles size={15} />

                        Focus on your target role's
                        skill gaps.
                      </strong>
                    </div>
                  )}

                  {/* Career roadmap visualization */}

                  {type === 'roadmap' && (
                    <div className="ts-road">
                      <div className="ts-road-stages">
                        <div className="ts-road-stage">
                          <span className="ts-road-icon"><Search size={17} aria-hidden="true" /></span>
                          <span className="ts-road-number">01</span>
                          <strong>Discover</strong>
                          <span className="ts-road-label">Identify skill gaps</span>
                        </div>
                        <div className="ts-road-stage">
                          <span className="ts-road-icon"><BookOpen size={17} aria-hidden="true" /></span>
                          <span className="ts-road-number">02</span>
                          <strong>Learn</strong>
                          <span className="ts-road-label">Follow personalised milestones</span>
                        </div>
                        <div className="ts-road-stage">
                          <span className="ts-road-icon"><TrendingUp size={17} aria-hidden="true" /></span>
                          <span className="ts-road-number">03</span>
                          <strong>Grow</strong>
                          <span className="ts-road-label">Track your development</span>
                        </div>
                      </div>
                      <div className="ts-road-progress">
                        <div><span>Illustrative progress</span><strong>3 of 5 milestones</strong></div>
                        <div className="ts-road-progress-track" role="progressbar" aria-label="Illustrative roadmap progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={60}>
                          <span />
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </motion.article>
            )
          )}
        </div>
      </motion.section>

      {/* ================================================
          CANDIDATE AND RECRUITER WORKSPACES
      ================================================ */}

      <motion.section
        {...reveal}
        className="ts-section ts-details"
        aria-labelledby="ts-workspaces-title"
      >
        <span className="ts-kicker">03 / TWO WORKSPACES</span>

        <h2 id="ts-workspaces-title">
          A clearer view of
          <br />
          <em>what comes next.</em>
        </h2>

        <p className="ts-lead">
          Purpose-built tools help candidates move forward and help recruiters
          make each shortlist easier to review.
        </p>

        <div className="ts-content-grid">
          <article className="ts-detail-card">
            <span className="ts-detail-label">CANDIDATE WORKSPACE</span>
            <h3>Make your experience work harder.</h3>
            <p>
              See where you stand, find relevant roles, and turn skill gaps into
              a practical growth plan.
            </p>
            <ul>
              <li>Keep resume versions and analysis history organized.</li>
              <li>Understand ATS scores with skill evidence and clear breakdowns.</li>
              <li>Explore semantic job matches and see which skills to build next.</li>
              <li>Get personalized coaching and role-based roadmaps when you choose.</li>
              <li>Return to saved guidance and track your learning progress.</li>
            </ul>
          </article>

          <article className="ts-detail-card">
            <span className="ts-detail-label">RECRUITER WORKSPACE</span>
            <h3>Find the signal in every application.</h3>
            <p>
              Move from job requirements to a reviewable shortlist with clear
              outcomes at every step.
            </p>
            <ul>
              <li>Turn job descriptions into editable required and preferred skills.</li>
              <li>Screen resume batches with clear per-file status and retry controls.</li>
              <li>Prioritize candidates with explainable rankings and skill evidence.</li>
              <li>Compare candidates, rescore, and review job-level analytics.</li>
              <li>Export screening results in a spreadsheet-safe CSV.</li>
            </ul>
          </article>
        </div>

        <p className="ts-detail-note">
          Scores support human review; hiring decisions remain with people.
        </p>
      </motion.section>

      {/* ================================================
          PRIVACY, SECURITY, AND ARCHITECTURE
      ================================================ */}

      <motion.section
        {...reveal}
        className="ts-section ts-details"
        aria-labelledby="ts-trust-title"
      >
        <span className="ts-kicker">04 / TRUST AND TECHNOLOGY</span>

        <h2 id="ts-trust-title">
          Thoughtful by design,
          <br />
          <em>clear about your data.</em>
        </h2>

        <div className="ts-content-grid">
          <article className="ts-detail-card">
            <span className="ts-detail-label">PRIVACY AND CONTROL</span>
            <h3>Your data, your choices.</h3>
            <ul>
              <li>Choose password sign-in or optional Google sign-in.</li>
              <li>Private resumes and account-owned records are protected by role and ownership checks.</li>
              <li>Export your account data or delete it and its stored files.</li>
              <li>AI coaching and roadmaps run only after your separate consent.</li>
            </ul>
            <p className="ts-detail-note">
              Coach requests remove email addresses, phone numbers, and links.
              Roadmap requests use role and skill-gap inputs, not full resume
              text. AI guidance never changes screening scores.
            </p>
          </article>

          <article className="ts-detail-card">
            <span className="ts-detail-label">INTELLIGENCE PIPELINE</span>
            <h3>One connected path from document to insight.</h3>
            <ol className="ts-pipeline-list">
              <li><strong>Understand</strong><span>Extract text from PDFs, with optional OCR for scanned pages.</span></li>
              <li><strong>Identify</strong><span>Find normalized skills and show where they appear.</span></li>
              <li><strong>Connect</strong><span>Use semantic embeddings to relate experience to roles.</span></li>
              <li><strong>Discover</strong><span>Search the job index with FAISS and a labelled TF-IDF fallback.</span></li>
              <li><strong>Explain</strong><span>Break down scores and skill gaps so people can review the evidence.</span></li>
            </ol>
          </article>
        </div>

        <div className="ts-detail-card ts-technology-card">
          <span className="ts-detail-label">TECHNOLOGY AND DEPLOYMENT</span>
          <div className="ts-technology-groups">
            {technologyGroups.map(({ title, Icon, items }) => (
              <article className="ts-tech-category" key={title}>
                <h3>
                  <span className="ts-tech-category-icon"><Icon size={16} aria-hidden="true" /></span>
                  {title}
                </h3>
                <ul className="ts-tech-list">
                  {items.map((technology) => (
                    <li className="ts-tech-chip" key={technology.name}>
                      <span>{technology.name}</span>
                    </li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
          <figure className="ts-architecture" aria-labelledby="ts-architecture-title">
            <figcaption className="ts-architecture-title" id="ts-architecture-title">Deployment architecture</figcaption>
            <div className="ts-arch-diagram" role="group" aria-label="Browser connects over HTTPS to Vercel and independently to the Azure API. FastAPI connects to Neon PostgreSQL and Gemini.">
              <div className="ts-arch-browser">Browser</div>
              <div className="ts-arch-targets">
                <article className="ts-arch-target ts-arch-frontend">
                  <span className="ts-arch-connection">HTTPS</span>
                  <div className="ts-arch-node">
                    <strong>Vercel</strong>
                    <span>React · TypeScript frontend</span>
                  </div>
                </article>
                <article className="ts-arch-target ts-arch-api">
                  <span className="ts-arch-connection">HTTPS</span>
                  <div className="ts-arch-node ts-arch-azure">
                    <strong>Microsoft Azure VM</strong>
                    <span>Caddy · Docker Compose · FastAPI</span>
                  </div>
                  <div className="ts-arch-integrations">
                    <div className="ts-arch-node"><strong>Neon PostgreSQL</strong><span>Database</span></div>
                    <div className="ts-arch-node"><strong>Gemini API</strong><span>Optional, consent-based AI</span></div>
                  </div>
                </article>
              </div>
            </div>
            <p className="ts-arch-dns"><Globe2 size={14} aria-hidden="true" /> Cloudflare DNS resolves the frontend and API hostnames.</p>
          </figure>
        </div>
      </motion.section>

      {/* ================================================
          CINEMATIC CALL TO ACTION
      ================================================ */}

      <motion.section
        {...reveal}
        className="ts-section ts-cta"
      >
        <div
          className="ts-cta-glow"
          aria-hidden="true"
        />

        <span className="ts-kicker">
          05 / YOUR NEXT CHAPTER
        </span>

        <h2>
          More than a resume.
          <br />

          <em>More possibilities.</em>
        </h2>

        <p>
          See your experience through a smarter lens.
        </p>

        <Link
          className="ts-primary"
          to="/app/upload"
        >
          Discover your potential

          <ArrowRight size={19} />
        </Link>
      </motion.section>

      {/* ================================================
          FOOTER
      ================================================ */}

      <footer className="ts-footer">
        <span className="ts-brand">
          <img className="ts-footer-brand-image" src="/brand/talentsync-neon-wordmark.png" alt="TalentSync AI" />
        </span>

        <span>
          Resume screening & career intelligence
        </span>

        <a href="#ts-top">
          Back to top ↑
        </a>
        <Link to="/privacy">Privacy notice</Link>
      </footer>
    </main>
  );
}
