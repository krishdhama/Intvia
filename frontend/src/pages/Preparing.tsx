/** `/preparing/:id` (FR-07, FR-11, FR-53, NFR-04). Polls status, then starts the interview. */
import { DevStateSwitcher, useDevState } from "../components/DevStateSwitcher";
import { Heading, Page } from "../components/layout";
import { Button, Card, Notice, Spinner } from "../components/ui";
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
