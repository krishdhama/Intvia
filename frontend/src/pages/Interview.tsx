/** `/interview/:id` Interview room (PNG page 03, focus mode; FR-12-FR-34, FR-45, FR-47, FR-49,
 * FR-51, FR-52). Mock turns today; real audio, VAD and MediaPipe are live checks. */
import { useState } from "react";
import { DevStateSwitcher, useDevState } from "../components/DevStateSwitcher";
import {
  CameraIcon,
  CameraOffIcon,
  EndCallIcon,
  KeyboardIcon,
  MicIcon,
  RepeatIcon,
  SkipIcon,
} from "../components/icons";
import { Page } from "../components/layout";
import {
  Button,
  Notice,
  Pill,
  RoundButton,
  Spinner,
  Waveform,
} from "../components/ui";
import { Link, navigate } from "../lib/router";
import TypedInterview from "./TypedInterview";
import { mockTurn } from "../mock/data";

const STATES = [
  "speaking", "listening", "answering", "thinking", "nudge", "typing", "mic_lost", "stt_fallback",
  "cam_denied", "tts_fallback", "reconnecting", "expired", "expired_partial", "closing",
] as const; // prettier-ignore

export default function Interview({ id }: { id: string }) {
  return import.meta.env.DEV && id === "demo" ? (
    <PreviewInterview id={id} />
  ) : (
    <TypedInterview key={id} id={id} />
  );
}

function PreviewInterview({ id }: { id: string }) {
  const state = useDevState(STATES, "listening");
  const [confirmEnd, setConfirmEnd] = useState(false);
  const [typed, setTyped] = useState("");
  const typing =
    state === "typing" || state === "mic_lost" || state === "stt_fallback";

  if (state === "expired" || state === "expired_partial") {
    return (
      <Page focus remainingS={0}>
        <div className="mx-auto max-w-xl space-y-4 text-center">
          <h1 className="font-serif text-3xl font-semibold text-brand">
            This interview has expired
          </h1>
          <p className="text-muted">
            There was no activity for more than 10 minutes.
          </p>
          {state === "expired_partial" ? (
            <Button onClick={() => navigate(`/report/${id}?state=partial`)}>
              See your partial report
            </Button>
          ) : (
            <Button onClick={() => navigate("/")}>Back to the start</Button>
          )}
        </div>
        <DevStateSwitcher states={STATES} />
      </Page>
    );
  }

  const caption =
    state === "nudge" ? mockTurn.silence_plan?.nudge1_text : mockTurn.text;
  return (
    <Page focus remainingS={mockTurn.remaining_s}>
      <div className="mx-auto flex max-w-3xl flex-col gap-6">
        {state === "reconnecting" && (
          <Notice tone="warn">
            Connection lost. Reconnecting… your interview is saved.
          </Notice>
        )}
        {state === "mic_lost" && (
          <Notice tone="warn">
            We lost your microphone. Type your answer below, or reconnect the
            mic.
          </Notice>
        )}
        {state === "stt_fallback" && (
          <Notice>
            Speech recognition is unavailable right now, so please type your
            answers.
          </Notice>
        )}
        {state === "tts_fallback" && (
          <Notice>
            The interviewer&apos;s voice is coming from your browser for now.
          </Notice>
        )}
        <div className="grid grid-cols-[1fr_12rem] gap-6">
          <div>
            <p className="text-sm font-medium text-success">Interviewer</p>
            <p
              aria-live="polite"
              className="mt-2 font-serif text-3xl leading-snug text-ink"
            >
              {caption}
            </p>
          </div>
          <div
            className="grid aspect-[4/3] place-items-center rounded-[10px] border border-line bg-page text-xs text-muted"
            aria-label="Self view"
          >
            {state === "cam_denied" ? "Camera off" : "Self view"}
          </div>
        </div>
        <Waveform active={state === "speaking" || state === "nudge"} />
        <div className="flex justify-center">
          {state === "thinking" ? (
            <Spinner label="Thinking…" />
          ) : state === "closing" ? (
            <Pill tone="info">Wrapping up. Your report is being written.</Pill>
          ) : (
            <Pill>
              <MicIcon />{" "}
              <strong>
                {state === "answering" ? "Recording…" : "Listening…"}
              </strong>{" "}
              We can hear you.
            </Pill>
          )}
        </div>
        {typing && (
          <form className="space-y-2" onSubmit={(e) => e.preventDefault()}>
            <label htmlFor="typed" className="text-sm font-medium">
              Type your answer
            </label>
            <textarea
              id="typed"
              rows={4}
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              className="w-full rounded-[6px] border border-line bg-surface p-3 text-sm"
            />
            <div className="flex justify-end">
              <Button type="submit" disabled={!typed.trim()}>
                Send answer
              </Button>
            </div>
          </form>
        )}
        <div className="flex justify-center gap-10">
          <RoundButton
            icon={<MicIcon />}
            label="Mic on"
            tone="success"
            aria-pressed="true"
          />
          <RoundButton
            icon={state === "cam_denied" ? <CameraOffIcon /> : <CameraIcon />}
            label={state === "cam_denied" ? "Camera off" : "Camera on"}
          />
          <RoundButton
            icon={<RepeatIcon />}
            label="Repeat"
            title="Repeat (R)"
          />
          <RoundButton icon={<SkipIcon />} label="Skip" title="Skip (S)" />
          <RoundButton icon={<KeyboardIcon />} label="Type instead" />
          <RoundButton
            icon={<EndCallIcon />}
            label="End interview"
            tone="danger"
            title="End (E)"
            onClick={() => setConfirmEnd(true)}
          />
        </div>
        {confirmEnd && (
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="end-title"
            className="mx-auto rounded-[12px] border border-line bg-surface p-6 text-center shadow-lg"
          >
            <p id="end-title" className="font-medium">
              End the interview now?
            </p>
            <p className="mt-1 text-sm text-muted">
              You&apos;ll get a report for what you answered.
            </p>
            <div className="mt-4 flex justify-center gap-3">
              <Button variant="secondary" onClick={() => setConfirmEnd(false)}>
                Keep going
              </Button>
              <Button
                variant="danger"
                onClick={() => navigate(`/report/${id}`)}
              >
                End interview
              </Button>
            </div>
          </div>
        )}
        <p className="text-center text-xs text-muted">
          Shortcuts: R repeat · S skip · E end.{" "}
          <Link href="/privacy" className="underline">
            Privacy
          </Link>
        </p>
      </div>
      <DevStateSwitcher states={STATES} />
    </Page>
  );
}
