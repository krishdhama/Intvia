/** `/check` Device check (FR-02, FR-06, FR-35, FR-46-FR-48; C4). Mock devices only today:
 * real getUserMedia, MediaPipe and on-device speech are live checks (LIVE-CHECKS L-14). */
import { DevStateSwitcher, useDevState } from "../components/DevStateSwitcher";
import { useEffect, useState } from "react";
import {
  ApiError,
  Client,
  clearPending,
  pendingSession,
  savedSession,
} from "../api/client";
import { loadSetup, setupAccepted, setupResume } from "../setup/store";
import { CameraIcon, CheckIcon, MicIcon } from "../components/icons";
import { Heading, Page, Stepper } from "../components/layout";
import { Button, Card, Notice } from "../components/ui";
import { navigate, useLocation } from "../lib/router";

const STATES = [
  "all_ok", "mic_denied", "cam_denied", "no_face", "voice_failed", "speech_unavailable",
  "speech_downloadable", "speech_downloading", "quota", "ip_limit", "active_session", "upload_rejected", "wake",
] as const; // prettier-ignore

const MESSAGES: Partial<Record<(typeof STATES)[number], [tone: "warn" | "danger" | "info", text: string]>> = {
  mic_denied: ["danger", "Microphone access is blocked. Allow it from the lock icon in the address bar, then reload."],
  cam_denied: ["warn", "Camera access is off. You can continue; the body-language section will be left out of your report."],
  no_face: ["warn", "We can't see your face clearly. Check your lighting and camera position."],
  voice_failed: ["warn", "The test voice didn't play. Your browser's voice will read the questions instead."],
  speech_unavailable: ["info", "On-device speech recognition isn't available in this browser. You can continue: we'll end each answer after a 2.5 s pause, and you can always type instead."],
  speech_downloading: ["info", "Downloading the English speech pack…"],
  quota: ["warn", "Today's free interviews are used up, try again after 05:30 IST."],
  ip_limit: ["warn", "You have used today's free interview from this network (1 per day)."],
  active_session: ["warn", "You already have an interview in progress in another tab."],
  wake: ["info", "Waking up the server (this can take up to a minute)."],
}; // prettier-ignore

export default function Check() {
  const { search } = useLocation();
  return import.meta.env.DEV && search.has("state") ? (
    <PreviewCheck />
  ) : (
    <SubmitSetup />
  );
}

function SubmitSetup() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const file = setupResume();
  const { jd, level } = loadSetup();
  useEffect(() => {
    const id = pendingSession();
    if (!file && id) navigate("/preparing/" + encodeURIComponent(id), true);
  }, [file]);
  const submit = async () => {
    if (!file || !level || !setupAccepted() || busy) return;
    setBusy(true);
    setError("");
    try {
      const id = await new Client().createSession(file, jd, level);
      navigate(`/preparing/${id}`, true);
    } catch (err) {
      const id = pendingSession();
      if (
        id &&
        (!(err instanceof ApiError) || err.status === 0 || err.status >= 500)
      ) {
        navigate("/preparing/" + encodeURIComponent(id), true);
        return;
      }
      if (id) clearPending(id);
      setError(
        err instanceof ApiError && err.code === "ip_daily_limit"
          ? "This network has used its daily interview. Its next slot opens at 00:00 UTC (05:30 India time)."
          : err instanceof ApiError
            ? err.message
            : "Could not submit your setup. Check your connection.",
      );
      setBusy(false);
    }
  };
  return (
    <Page>
      <Card className="mx-auto max-w-xl">
        <Heading
          title="Review your session"
          sub="Check your details before the interview is prepared."
        />
        {!file || !level ? (
          <>
            <Notice>
              Select your resume, job description and level to continue.
            </Notice>
            <Button onClick={() => navigate("/setup")}>Back to setup</Button>
          </>
        ) : !setupAccepted() ? (
          <Button onClick={() => navigate("/consent")}>Review consent</Button>
        ) : (
          <div className="space-y-4">
            <p>
              <strong>{file.name}</strong> · {level.toUpperCase()}
            </p>
            <details className="brief-details">
              <summary>Review job description</summary>
              <p>{jd}</p>
            </details>
            <Notice>
              Submitting uses this network’s daily session. The 30-minute timer
              begins when you start the prepared interview.
            </Notice>
            {busy && (
              <Notice>
                Sending your upload and connecting to the interview service.
                Your timer has not started.
              </Notice>
            )}
            {error && (
              <Notice tone="danger">
                {error}{" "}
                {savedSession() && (
                  <a
                    className="underline"
                    href={
                      "/preparing/" + encodeURIComponent(savedSession() || "")
                    }
                  >
                    Open your last session
                  </a>
                )}
              </Notice>
            )}
            <Button disabled={busy} onClick={submit}>
              {busy ? "Submitting..." : "Submit and prepare interview"}
            </Button>
            <Button
              disabled={busy}
              variant="secondary"
              onClick={() => navigate("/setup")}
            >
              Edit setup
            </Button>
          </div>
        )}
      </Card>
    </Page>
  );
}

function PreviewCheck() {
  const state = useDevState(STATES, "all_ok");
  const msg = MESSAGES[state];
  const micOk = state !== "mic_denied";
  const camOk = state !== "cam_denied";
  const start = () => {
    if (state === "quota") return navigate("/?state=quota");
    if (state === "upload_rejected")
      return navigate("/setup?state=rejected_upload");
    navigate("/preparing/demo");
  };
  return (
    <Page>
      <div className="grid grid-cols-[10rem_1fr] gap-10 rounded-[12px] border border-line bg-surface p-10">
        <Stepper current="Setup" />
        <div className="space-y-5">
          <Heading
            title="Check your devices"
            sub="Make sure we can hear and see you before the interview starts."
          />
          {msg && <Notice tone={msg[0]}>{msg[1]}</Notice>}
          <div className="grid grid-cols-2 gap-4">
            <Card
              title={
                <span className="flex items-center gap-2">
                  <MicIcon /> Microphone
                </span>
              }
            >
              <div
                className="h-2 rounded-full bg-line"
                role="meter"
                aria-label="Microphone level"
                aria-valuenow={micOk ? 60 : 0}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div
                  className="h-2 rounded-full bg-success"
                  style={{ width: micOk ? "60%" : "0%" }}
                />
              </div>
              <p className="mt-3 text-sm text-muted">
                {micOk
                  ? "Say something: the bar should move."
                  : "Microphone blocked."}
              </p>
            </Card>
            <Card
              title={
                <span className="flex items-center gap-2">
                  <CameraIcon /> Camera
                </span>
              }
            >
              <div className="grid aspect-video place-items-center rounded-[6px] bg-page text-sm text-muted">
                {camOk ? "Camera preview" : "Camera off"}
              </div>
              {camOk && state !== "no_face" && (
                <p className="mt-3 flex items-center gap-2 text-sm text-success">
                  <CheckIcon /> Face detected
                </p>
              )}
            </Card>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="secondary">Play test voice</Button>
            {state === "speech_downloadable" && (
              <Button variant="secondary">Install speech pack</Button>
            )}
          </div>
          <div className="flex justify-between">
            <Button variant="secondary" onClick={() => navigate("/consent")}>
              Back
            </Button>
            <Button
              disabled={
                !micOk || ["ip_limit", "active_session"].includes(state)
              }
              onClick={start}
            >
              Start interview
            </Button>
          </div>
        </div>
      </div>
      <DevStateSwitcher states={STATES} />
    </Page>
  );
}
