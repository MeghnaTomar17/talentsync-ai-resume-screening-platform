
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
} from 'lucide-react';

import './landing.css';

// ======================================================
// DATA & CONFIGURATION
// ======================================================

const features = [
  {
    title: 'Beyond keywords.',
    text: 'Semantic search understands the meaning behind experience, not just the words on a page.',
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
    text: 'A personalized learning roadmap aligned with your target role.',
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
  'Start with a PDF resume.',
  'Identify relevant skills and experience.',
  'Discover roles using semantic similarity.',
  'Understand alignment through ATS scoring.',
  'Turn gaps into actionable career guidance.',
];

const skills = [
  'Python',
  'FastAPI',
  'Docker',
  'SQL',
];

const stack = [
  'React',
  'FastAPI',
  'FAISS',
  'SentenceTransformers',
  'Gemini',
  'PDF parsing',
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
                  aria-hidden="true"
                >
                  {/* Semantic matching visualization */}

                  {type === 'semantic' && (
                    <div className="ts-match">
                      <span>Experience</span>

                      <i>✦</i>

                      <span>Target role</span>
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
                      {['Discover', 'Learn', 'Grow'].map(
                        (stage) => (
                          <span key={stage}>
                            <CheckCircle2 size={16} />

                            {stage}
                          </span>
                        )
                      )}
                    </div>
                  )}
                </div>
              </motion.article>
            )
          )}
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
          03 / YOUR NEXT CHAPTER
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
