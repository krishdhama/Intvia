import { useEffect, useState } from "react";
import { Page } from "../components/layout";
import {
  BookIcon,
  LayersIcon,
  MicIcon,
  TargetIcon,
  UploadIcon,
  BarsIcon,
} from "../components/icons";
import { Link } from "../lib/router";
import { pendingSession, savedSession } from "../api/client";

const features = [
  [
    UploadIcon,
    "Your résumé",
    "Practice explaining decisions from the projects and experience you bring.",
  ],
  [
    TargetIcon,
    "Your target role",
    "The job description shapes which skills and trade-offs come up.",
  ],
  [
    LayersIcon,
    "Adaptive questions",
    "A detail in your answer can become the next follow-up.",
  ],
  [
    MicIcon,
    "Voice or text",
    "Record and send an answer, or take your time and type.",
  ],
  [
    BarsIcon,
    "Evidence-led feedback",
    "Review the questions, your answers, and feedback alongside quoted examples.",
  ],
  [
    BookIcon,
    "A focused study plan",
    "Turn the assessment into specific topics to practice next.",
  ],
] as const;
const steps = [
  ["Select your résumé", "Choose a text-based PDF or DOCX, up to 5 MB."],
  [
    "Bring the job description",
    "Paste the role and choose Intern, SDE-1, or SDE-2.",
  ],
  [
    "Take the interview",
    "Review consent, prepare the session, then start the timer when ready.",
  ],
  [
    "Review your feedback",
    "Read the transcript, review your strengths, and pick your next practice topic.",
  ],
];
const faq = [
  [
    "How does the interview work?",
    "Intvia uses your résumé, target job, and level to prepare a software interview. Once you start the timer, you have up to 30 minutes. You can finish earlier and generate your report.",
  ],
  [
    "What should I upload?",
    "Choose a text-based PDF or DOCX résumé up to 5 MB and paste at least 200 characters from the target job description.",
  ],
  [
    "How many interviews can I start?",
    "One session per public IP per quota day. Submitting your setup uses the slot. It resets at 00:00 UTC (05:30 India time). A shared daily AI budget also applies.",
  ],
  [
    "Do I need a microphone?",
    "Typing works without a microphone. For voice, allow microphone access, record your answer, stop, and send it. The interview can also provide audio for questions.",
  ],
  [
    "How is feedback generated?",
    "The interview engine evaluates your answers against the role and level. Your report brings together ratings, answer evidence, feedback, and a prioritized study plan.",
  ],
  [
    "What happens to my data?",
    "Your selected résumé stays in browser memory until you submit. The service processes submitted material to run the interview. Reports and transcripts expire after 24 hours, and you can delete yours earlier from the report.",
  ],
];
const exchange = [
  ["Interviewer", "Tell me about a change you made to improve an API."],
  [
    "Candidate",
    "I cached our product catalog. It cut repeat database reads, but prices sometimes stayed stale.",
  ],
  [
    "Interviewer",
    "How would you invalidate a cached price immediately after an update?",
  ],
];
const audiences = [
  [
    "Internship applicants",
    "Use a class or side project to explain the fundamentals behind your choices.",
  ],
  [
    "New graduates",
    "Connect coursework and project experience to requirements in your first job description.",
  ],
  [
    "Web developers",
    "Practice talking through API behavior, browser performance, and trade-offs in your own stack.",
  ],
  [
    "Software engineers",
    "Rehearse the reasoning behind ownership, design decisions, and production changes.",
  ],
];
export default function Landing() {
  const [turn, setTurn] = useState(0);
  const previous = pendingSession() || savedSession();
  const line = exchange[turn] ?? exchange[0];
  useEffect(() => {
    if (!("IntersectionObserver" in window)) return;
    const observer = new IntersectionObserver((entries) => {
      for (const e of entries)
        if (e.isIntersecting) {
          e.target.classList.add("entered");
          observer.unobserve(e.target);
        }
    });
    document
      .querySelectorAll(".landing .chapter")
      .forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);
  return (
    <Page wide>
      <div className="landing">
        <section className="hero">
          <picture>
            <source
              media="(max-width: 680px)"
              srcSet="/images/interview-studio-mobile.webp"
            />
            <img
              src="/images/interview-studio.webp"
              alt=""
              width="1600"
              height="800"
              fetchPriority="high"
            />
          </picture>
          <div className="hero-copy">
            <p className="eyebrow">
              <i /> AI interview practice
            </p>
            <h1>
              DON’T JUST
              <br />
              PREPARE.
              <br />
              <em>PERFORM.</em>
            </h1>
            <p className="hero-summary">
              Personalized technical interviews shaped by your résumé, your
              target role, and what you say next.
            </p>
            <div className="actions">
              <Link className="action" href="/setup">
                Start your interview <span aria-hidden="true">↗</span>
              </Link>
              <a className="text-action" href="#how">
                How it works ↓
              </a>
            </div>
          </div>
        </section>
        {previous && (
          <div className="resume-strip">
            <Link href={"/preparing/" + encodeURIComponent(previous)}>
              Return to your last session →
            </Link>
          </div>
        )}
        <section className="chapter split demo">
          <div>
            <p className="eyebrow">Interview preview</p>
            <h2>
              One answer.
              <br />
              <em>A new direction.</em>
            </h2>
            <p>
              Try this illustrative exchange. Watch how one detail about stale
              prices shapes the follow-up.
            </p>
          </div>
          <div className="demo-console">
            <div className="console-top">
              <span>Sample conversation</span>
              <span>{turn + 1} / 3</span>
            </div>
            <div className="dialogue" aria-live="polite">
              <b>{line?.[0]}</b>
              <p>{line?.[1]}</p>
            </div>
            <button
              className="text-action"
              onClick={() => setTurn((turn + 1) % 3)}
            >
              {
                [
                  "Show sample answer →",
                  "Show follow-up →",
                  "Replay exchange ↺",
                ][turn]
              }
            </button>
          </div>
        </section>
        <section id="features" className="chapter">
          <p className="eyebrow">Features</p>
          <h2>Inside the interview.</h2>
          <div className="feature-grid">
            {features.map(([Icon, title, copy]) => (
              <article key={title}>
                <Icon />
                <h3>{title}</h3>
                <p>{copy}</p>
              </article>
            ))}
          </div>
        </section>
        <section id="how" className="chapter split journey">
          <div>
            <p className="eyebrow">How it works</p>
            <h2>
              From résumé
              <br />
              to <em>rehearsal.</em>
            </h2>
            <img
              className="journey-photo"
              src="/images/preparation.webp"
              alt="A notebook with a sketched system design beside a keyboard"
              width="800"
              height="410"
              loading="lazy"
            />
          </div>
          <ol>
            {steps.map(([title, copy], i) => (
              <li key={title}>
                <span>0{i + 1}</span>
                <div>
                  <h3>{title}</h3>
                  <p>{copy}</p>
                </div>
              </li>
            ))}
          </ol>
        </section>
        <section className="chapter audience">
          <p className="eyebrow">Who it’s for</p>
          <h2>Bring your experience.</h2>
          <div>
            {audiences.map(([title, copy]) => (
              <article key={title}>
                <h3>{title}</h3>
                <p>{copy}</p>
              </article>
            ))}
          </div>
        </section>
        <section className="chapter split report-preview">
          <div>
            <p className="eyebrow">Report preview</p>
            <h2>
              Know what to
              <br />
              <em>work on next.</em>
            </h2>
            <p>
              Trace an answer from the transcript to feedback and a concrete
              practice task.
            </p>
          </div>
          <article className="paper">
            <small>Illustrative report excerpt</small>
            <h3>Cache invalidation</h3>
            <dl>
              <dt>Transcript</dt>
              <dd>“Prices sometimes stayed stale.”</dd>
              <dt>Feedback</dt>
              <dd>
                You identified a consistency risk. Explain how long a stale
                value could persist.
              </dd>
              <dt>Study plan</dt>
              <dd>
                Compare a time-to-live policy with invalidation on write. Walk
                through a failed update.
              </dd>
            </dl>
          </article>
        </section>
        <section id="faq" className="chapter split faq">
          <div>
            <p className="eyebrow">FAQ</p>
            <h2>Before you start.</h2>
          </div>
          <div>
            {faq.map(([q, a]) => (
              <details key={q}>
                <summary>{q}</summary>
                <p>{a}</p>
              </details>
            ))}
          </div>
        </section>
        <section className="closing">
          <div>
            <h2>Take your seat.</h2>
            <p>Bring the role you want to practice for.</p>
          </div>
          <Link className="action" href="/setup">
            Start your interview ↗
          </Link>
        </section>
      </div>
    </Page>
  );
}
