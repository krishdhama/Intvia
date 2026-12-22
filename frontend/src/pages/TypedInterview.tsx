import { useEffect, useState } from "react";
import { ApiError, Client } from "../api/client";
import type { Turn } from "../api/types";
import { Page } from "../components/layout";
import { Button, Card, Notice, Spinner } from "../components/ui";
import VoiceAnswer from "../interview/VoiceAnswer";
import { KeystrokeTimeline } from "../interview/timeline";
import { Link, navigate } from "../lib/router";

const client = new Client();
function displayTurn(turn: Turn) {
  const now = performance.now() / 1000;
  return {
    turn,
    timeline: new KeystrokeTimeline(now),
    deadline: now + turn.remaining_s,
  };
}

export default function TypedInterview({ id }: { id: string }) {
  const [current, setCurrent] = useState<ReturnType<typeof displayTurn> | null>(
    null,
  );
  const [clip, setClip] = useState<Blob | null>(null);
  const [turnNumber, setTurnNumber] = useState(0);
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [confirmEnd, setConfirmEnd] = useState(false);
  const [remaining, setRemaining] = useState(0);
  useEffect(() => {
    let active = true;
    client
      .currentTurn(id)
      .then((turn) => {
        if (active) {
          setCurrent(displayTurn(turn));
          setRemaining(turn.remaining_s);
        }
      })
      .catch((err) => {
        if (active)
          setError(
            err instanceof ApiError
              ? err.message
              : "Could not load the current question.",
          );
      });
    return () => {
      active = false;
    };
  }, [id, attempt]);
  useEffect(() => {
    if (!current || current.turn.done) return;
    const timer = setInterval(
      () =>
        setRemaining(Math.max(0, current.deadline - performance.now() / 1000)),
      1000,
    );
    return () => clearInterval(timer);
  }, [current]);

  async function submit(end = false) {
    if (
      !current ||
      current.turn.done ||
      busy ||
      error ||
      (!end && !answer.trim() && !clip)
    )
      return;
    setBusy(true);
    try {
      // A lost response can follow a successful submission. Read the latest turn before retrying.
      const result = await client.sendEvent(
        id,
        end
          ? { type: "control", action: "end" }
          : clip
            ? {
                type: "answer",
                audio: clip,
                fallback_transcript: answer.trim(),
              }
            : {
                type: "answer",
                transcript: answer.trim(),
                timeline: JSON.stringify(current.timeline.build()),
              },
        0,
      );
      if (result.done) {
        navigate(`/report/${id}`, true);
        return;
      }
      setClip(null);
      setTurnNumber((n) => n + 1);
      setCurrent(displayTurn(result.turn));
      setRemaining(result.remaining_s);
      setAnswer("");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not confirm your submission.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <Page focus={!!current} remainingS={remaining}>
      <Card className="mx-auto max-w-2xl space-y-4">
        {error ? (
          <>
            <Notice tone="danger">{error}</Notice>
            <Button
              onClick={() => {
                setClip(null);
                setCurrent(null);
                setAnswer("");
                setError("");
                setAttempt((n) => n + 1);
              }}
            >
              Load current question
            </Button>
            <Link href={`/preparing/${id}`} className="underline">
              Check session status
            </Link>
          </>
        ) : !current ? (
          <Spinner label="Loading your question..." />
        ) : (
          <>
            <h1 className="text-sm font-medium text-success">Interviewer</h1>
            <p aria-live="polite" className="font-serif text-3xl text-ink">
              {current.turn.text}
            </p>
            {current.turn.audio_mp3_b64 && (
              <audio
                aria-label="Interviewer audio"
                controls
                src={`data:audio/mpeg;base64,${current.turn.audio_mp3_b64}`}
              />
            )}
            {confirmEnd ? (
              <div
                role="group"
                aria-label="End interview"
                className="space-y-3"
              >
                <p>
                  End the interview and generate your report from the answers
                  already sent?
                </p>
                <Button
                  disabled={busy}
                  variant="secondary"
                  onClick={() => setConfirmEnd(false)}
                >
                  Keep interviewing
                </Button>
                <Button
                  disabled={busy}
                  variant="danger"
                  onClick={() => void submit(true)}
                >
                  Finish and view report
                </Button>
              </div>
            ) : (
              !current.turn.done && (
                <form
                  className="space-y-3"
                  onSubmit={(e) => {
                    e.preventDefault();
                    void submit();
                  }}
                >
                  <VoiceAnswer
                    key={turnNumber}
                    disabled={busy}
                    onChange={setClip}
                  />
                  <label htmlFor="typed-answer" className="block font-medium">
                    Type your answer
                  </label>
                  <textarea
                    id="typed-answer"
                    rows={5}
                    disabled={busy}
                    value={answer}
                    onChange={(e) => {
                      current.timeline.keystroke();
                      setAnswer(e.target.value);
                    }}
                    className="w-full rounded-[6px] border border-line p-3"
                  />
                  <Button
                    type="submit"
                    disabled={busy || (!answer.trim() && !clip)}
                  >
                    {busy ? "Waiting for interviewer..." : "Send answer"}
                  </Button>
                  <Button
                    disabled={busy}
                    variant="secondary"
                    onClick={() => {
                      setClip(null);
                      setConfirmEnd(true);
                    }}
                  >
                    End interview
                  </Button>
                </form>
              )
            )}
          </>
        )}
      </Card>
    </Page>
  );
}
