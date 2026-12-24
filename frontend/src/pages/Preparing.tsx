/** `/preparing/:id` (FR-07, FR-11, FR-53, NFR-04). Polls status, then starts the interview. */
import { useEffect, useState } from "react";
import {
  ApiError,
  Client,
  pendingSession,
  rememberSession,
} from "../api/client";
import type { SessionInfo } from "../api/types";
import { DevStateSwitcher, useDevState } from "../components/DevStateSwitcher";
import { Heading, Page } from "../components/layout";
import { Button, Card, Notice, Spinner } from "../components/ui";
import { openingDraft } from "../setup/store";
import { navigate } from "../lib/router";

const STATES = [
  "preparing",
  "slow",
  "resume_warning",
  "ready",
  "unsupported_role",
  "failed",
  "not_found",
  "wake",
] as const;

export default function Preparing({ id }: { id: string }) {
  return import.meta.env.DEV && id === "demo" ? (
    <PreviewPreparing id={id} />
  ) : (
    <LivePreparing key={id} id={id} />
  );
}

function LivePreparing({ id }: { id: string }) {
  const [info, setInfo] = useState<SessionInfo | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const client = new Client();
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    const slowTimer = setTimeout(() => {
      if (active) setSlow(true);
    }, 20000);
    let missingReads = 0;
    async function poll() {
      try {
        const next = await client.status(id);
        if (!active) return;
        if (pendingSession() === id) rememberSession(id);
        if (next.status === "reporting" || next.status === "done") {
          navigate(`/report/${id}`, true);
          return;
        }
        setInfo(next);
        if (next.status === "preparing") timer = setTimeout(poll, 1500);
        else clearTimeout(slowTimer);
      } catch (err) {
        if (!active) return;
        if (
          err instanceof ApiError &&
          err.status === 404 &&
          pendingSession() === id
        ) {
          if (++missingReads < 8) {
            timer = setTimeout(poll, 1500);
            return;
          }
          setError(
            "Your upload has not been confirmed. Check again, or select the file again in setup. Retrying uses the same recovery ID.",
          );
          return;
        }
        if (active)
          setError(
            err instanceof ApiError
              ? err.message
              : "Could not read the session status.",
          );
      }
    }
    void poll();
    return () => {
      active = false;
      clearTimeout(timer);
      clearTimeout(slowTimer);
    };
  }, [id, attempt]);
  const [draft, setDraft] = useState(() => openingDraft.get(id) || "");
  const [starting, setStarting] = useState(false);
  async function enterRoom() {
    if (starting) return;
    setStarting(true);
    try {
      if (info?.status === "ready") await new Client().start(id);
      navigate(`/interview/${id}`, true);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not start the interview.",
      );
      setStarting(false);
    }
  }
  const failed = info?.error_code;
  return (
    <Page>
      <Card className="mx-auto max-w-xl space-y-4">
        <Heading
          title={
            info?.status === "ready"
              ? "Your interview is ready"
              : "Interview preparation"
          }
        />
        {info?.opening_question && (
          <div className="brief-details space-y-2">
            <p className="eyebrow">Opening question</p>
            <p>{info.opening_question}</p>
            <label htmlFor="opening-draft">
              Draft your answer while we prepare
            </label>
            <textarea
              id="opening-draft"
              className="w-full border border-line rounded p-3"
              value={draft}
              onChange={(e) => {
                setDraft(e.target.value);
                openingDraft.set(id, e.target.value);
              }}
            />
          </div>
        )}
        {error ? (
          <>
            <Notice tone="danger">{error}</Notice>
            <Button
              onClick={() => {
                setError("");
                setAttempt((n) => n + 1);
              }}
            >
              Check again
            </Button>
          </>
        ) : !info || info.status === "preparing" ? (
          <Spinner
            label={
              slow
                ? "Still preparing your interview..."
                : info
                  ? "Upload received. Preparing your interview. You can refresh this page."
                  : "Checking your submission?"
            }
          />
        ) : info.status === "failed" ? (
          <Notice tone="danger">
            {failed === "unsupported_role"
              ? "Please use a software engineering job description."
              : failed === "resume_unreadable"
                ? "We could not read your resume. Try a text-based PDF or DOCX."
                : failed === "session_expired"
                  ? "This session has expired."
                  : "The service could not prepare this interview."}
          </Notice>
        ) : (
          <>
            {info.status === "ready" || info.status === "in_progress" ? (
              <Button onClick={enterRoom} disabled={starting}>
                {starting
                  ? "Opening interview..."
                  : info.status === "ready"
                    ? "Start timed interview"
                    : "Resume interview"}
              </Button>
            ) : (
              <p role="status">Session status: {info.status}.</p>
            )}
            {info.warning === "resume_not_software" && (
              <Notice tone="warn">
                Questions will focus on the job description because the resume
                appears to be outside software engineering.
              </Notice>
            )}
          </>
        )}
        {(error || info?.status === "failed") && (
          <Button variant="secondary" onClick={() => navigate("/setup")}>
            Back to setup
          </Button>
        )}
      </Card>
    </Page>
  );
}

function PreviewPreparing({ id }: { id: string }) {
  const state = useDevState(STATES, "preparing");
  return (
    <Page>
      <Card className="mx-auto max-w-xl text-center">
        <Heading
          title="Preparing your interview"
          sub="Reading your resume and the job description, and planning topics."
        />
        <div className="space-y-4">
          {["preparing", "slow", "resume_warning", "wake"].includes(state) && (
            <Spinner label="Elapsed 0:07" />
          )}
          {state === "slow" && <Notice>Taking longer than usual…</Notice>}
          {state === "wake" && (
            <Notice>
              Waking up the server (this can take up to a minute).
            </Notice>
          )}
          {state === "resume_warning" && (
            <Notice tone="warn">
              Your resume doesn&apos;t look like a software resume. You can
              continue; questions will focus on the job description.
            </Notice>
          )}
          {state === "ready" && (
            <Button onClick={() => navigate(`/interview/${id}`)}>
              Start the interview
            </Button>
          )}
          {state === "unsupported_role" && (
            <Notice tone="danger">
              Intvia is built for software engineering roles.{" "}
              <button
                type="button"
                className="underline"
                onClick={() => navigate("/setup?state=unsupported_role")}
              >
                Back to setup
              </button>
            </Notice>
          )}
          {state === "failed" && (
            <Notice tone="danger">
              Setup failed: the AI service is unavailable right now.{" "}
              <button
                type="button"
                className="underline"
                onClick={() => navigate("/setup")}
              >
                Back to setup
              </button>
            </Notice>
          )}
          {state === "not_found" && (
            <Notice tone="danger">
              This interview no longer exists.{" "}
              <button
                type="button"
                className="underline"
                onClick={() => navigate("/")}
              >
                Go home
              </button>
            </Notice>
          )}
        </div>
      </Card>
      <DevStateSwitcher states={STATES} />
    </Page>
  );
}
