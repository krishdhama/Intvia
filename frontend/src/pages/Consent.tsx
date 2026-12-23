/** `/consent` (FR-05, FR-41-FR-43). Informed consent before any data leaves the browser. */
import { useState } from "react";
import { DevStateSwitcher, useDevState } from "../components/DevStateSwitcher";
import { Heading, Page, Stepper } from "../components/layout";
import { Button, Notice } from "../components/ui";
import { Link, navigate } from "../lib/router";
import { acceptSetup, hasSetup } from "../setup/store";

const STATES = ["ready", "no_setup"] as const;

export default function Consent() {
  const state = useDevState(STATES, "ready");
  const [agreed, setAgreed] = useState(false);
  const missing = state === "no_setup" || (!import.meta.env.DEV && !hasSetup());
  return (
    <Page>
      <div className="grid grid-cols-[10rem_1fr] gap-10 rounded-[12px] border border-line bg-surface p-10">
        <Stepper current="Setup" />
        <div className="max-w-2xl space-y-5">
          <Heading
            title="Before we start"
            sub="Here is exactly what happens to your data."
          />
          {missing ? (
            <Notice tone="warn">
              Your setup details are missing.{" "}
              <Link href="/setup" className="text-primary underline">
                Go back to setup
              </Link>
              .
            </Notice>
          ) : (
            <>
              <ul className="list-disc space-y-2 pl-5 text-sm">
                <li>
                  Your résumé, job description and submitted answers are sent to
                  our server and to Cloudflare Workers AI to run the interview.
                </li>
                <li>
                  You can type every answer. If you choose to record, microphone
                  permission is requested in the interview room and your
                  submitted audio is processed for transcription.
                </li>
                <li>
                  Your resume text and the interviewer audio are deleted as soon
                  as your report is ready.
                </li>
                <li>
                  Your report and transcript are deleted after 24 hours, or
                  right away when you press &quot;Delete my data now&quot;.
                </li>
              </ul>
              <label className="flex items-start gap-3 text-sm">
                <input
                  type="checkbox"
                  className="mt-1 accent-primary"
                  checked={agreed}
                  onChange={(e) => setAgreed(e.target.checked)}
                />
                <span>
                  I understand and agree.{" "}
                  <Link href="/privacy" className="text-primary underline">
                    Read the full privacy page
                  </Link>
                  .
                </span>
              </label>
              <div className="flex justify-between">
                <Button variant="secondary" onClick={() => navigate("/setup")}>
                  Back
                </Button>
                <Button
                  disabled={!agreed}
                  onClick={() => {
                    acceptSetup();
                    navigate("/check");
                  }}
                >
                  Continue
                </Button>
              </div>
            </>
          )}
        </div>
      </div>
      <DevStateSwitcher states={STATES} />
    </Page>
  );
}
