/** `/` Landing (PNG page 01; FR-01, FR-45, FR-46, NFR-05, NFR-10). */
import { DevStateSwitcher, useDevState } from "../components/DevStateSwitcher";
import { BarsIcon, LayersIcon, MicIcon } from "../components/icons";
import { Page } from "../components/layout";
import { Button, Notice } from "../components/ui";
import { Link, navigate } from "../lib/router";

const STATES = [
  "ready",
  "loading",
  "wake",
  "quota",
  "unsupported",
  "error",
  "resume",
] as const;

const FEATURES = [
  { icon: <MicIcon />, text: "Voice interview (30 minutes)" },
  { icon: <LayersIcon />, text: "Personalised questions" },
  { icon: <BarsIcon />, text: "Scores and a study plan" },
];

export default function Landing() {
  const state = useDevState(STATES, "ready");
  const blocked =
    state === "quota" ||
    state === "unsupported" ||
    state === "error" ||
    state === "loading";
  return (
    <Page>
      <div className="grid grid-cols-[1.1fr_1fr] items-center gap-10">
        <div>
          <h1 className="font-serif text-5xl leading-tight font-semibold text-brand">
            Practise a real technical interview with AI.
          </h1>
          <p className="mt-5 max-w-md text-lg text-ink">
            A free, voice-based mock interviewer that asks personalised
            questions, listens to your answers and gives a detailed report with
            a study plan.
          </p>
          <ul className="mt-8 flex gap-8 text-sm">
            {FEATURES.map((f) => (
              <li key={f.text} className="flex max-w-36 items-center gap-3">
                <span className="text-brand">{f.icon}</span>
                {f.text}
              </li>
            ))}
          </ul>
          <div className="mt-8 space-y-3">
            {state === "loading" && <Notice>Checking the server…</Notice>}
            {state === "wake" && (
              <Notice>
                Waking up the server (this can take up to a minute).
              </Notice>
            )}
            {state === "quota" && (
              <Notice tone="warn">
                Today&apos;s free interviews are used up, try again after 05:30
                IST.
              </Notice>
            )}
            {state === "unsupported" && (
              <Notice tone="warn">
                Intvia needs desktop Chrome or Edge with a microphone. Mobile is
                not supported.
              </Notice>
            )}
            {state === "error" && (
              <Notice tone="danger">
                Server unavailable, try again later.
              </Notice>
            )}
            {state === "resume" && (
              <Notice>
                You have an interview in progress.{" "}
                <Link
                  href="/interview/demo"
                  className="font-medium text-primary underline"
                >
                  Resume your interview
                </Link>
              </Notice>
            )}
          </div>
          <div className="mt-6 flex gap-4">
            <Button disabled={blocked} onClick={() => navigate("/setup")}>
              Start a mock interview
            </Button>
            <Button variant="secondary" onClick={() => navigate("/about")}>
              How it works
            </Button>
          </div>
        </div>
        <Illustration />
      </div>
      <DevStateSwitcher states={STATES} />
    </Page>
  );
}

/** Muted line drawing (laptop, plant, mug, books) as in the PNG; decorative. */
function Illustration() {
  return (
    <svg
      viewBox="0 0 420 320"
      className="w-full text-brand"
      aria-hidden="true"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
    >
      <path
        d="M300 230c10-60 40-120 80-160M330 150c-30-10-50 0-60 20 25 5 45 0 60-20ZM355 100c5-30 25-45 45-50-5 25-20 45-45 50ZM345 190c25-15 45-10 55 5-20 10-40 8-55-5Z"
        fill="#cfe0d4"
      />
      <rect x="120" y="120" width="190" height="120" rx="8" fill="#ffffff" />
      <path d="M100 250h230l-15 12H115Z" fill="#eef2ef" />
      <g stroke="#2447d6" strokeWidth="4" strokeLinecap="round">
        <path d="M180 180v0M195 172v16M210 164v32M225 170v20M240 178v4" />
      </g>
      <path
        d="M60 200h40v45a8 8 0 0 1-8 8H68a8 8 0 0 1-8-8ZM100 212c12 0 12 22 0 22"
        fill="#ffffff"
      />
      <path d="M340 250h70M345 238h60M350 226h50" />
    </svg>
  );
}
