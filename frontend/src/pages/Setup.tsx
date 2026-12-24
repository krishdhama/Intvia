/** `/setup` (PNG page 02; FR-02, FR-03, FR-04, FR-08, FR-53). */
import { Client } from "../api/client";
import { useEffect, useState } from "react";
import type { Level } from "../api/types";
import { DevStateSwitcher, useDevState } from "../components/DevStateSwitcher";
import { Heading, Page, Stepper } from "../components/layout";
import { Button, Notice } from "../components/ui";
import { navigate } from "../lib/router";
import { JdTextarea, LevelPicker, ResumeDropzone } from "../setup/fields";
import { loadSetup, saveSetup, setupResume } from "../setup/store";
import { canContinue } from "../setup/validate";

const STATES = [
  "empty",
  "unsupported_role",
  "resume_unreadable",
  "rejected_upload",
  "unsupported",
] as const;

const RETURN_REASONS: Record<string, string> = {
  unsupported_role:
    "Intvia is built for software engineering roles. Please paste a software job description.",
  resume_unreadable:
    "We could not read text from your resume. Try another PDF or DOCX (not a scanned image).",
  rejected_upload:
    "The server rejected that file. Please upload a PDF or DOCX up to 5 MB.",
};

export default function Setup() {
  const state = useDevState(STATES, "empty");
  useEffect(() => {
    void new Client().health().catch(() => undefined);
  }, []);
  const saved = loadSetup();
  const [file, setFile] = useState<File | null>(setupResume());
  const [jd, setJd] = useState(saved.jd);
  const [level, setLevel] = useState<Level | null>(saved.level);
  const ok = canContinue(file, jd, level) && state !== "unsupported";
  const reason = RETURN_REASONS[state];

  const next = () => {
    saveSetup({ jd, level }, file);
    navigate("/consent");
  };

  return (
    <Page>
      <div className="grid grid-cols-[10rem_1fr] gap-10 rounded-[12px] border border-line bg-surface p-10">
        <Stepper current="Setup" />
        <form
          className="space-y-6"
          onSubmit={(e) => {
            e.preventDefault();
            if (ok) next();
          }}
        >
          <Heading
            title="Set up your interview"
            sub="Choose what you want to practice. You’ll review these details before anything is sent."
          />
          {reason && <Notice tone="danger">{reason}</Notice>}
          {state === "unsupported" && (
            <Notice tone="warn">
              Intvia needs desktop Chrome or Edge with a microphone.
            </Notice>
          )}
          <ResumeDropzone file={file} onFile={setFile} />
          <JdTextarea value={jd} onChange={setJd} />
          <LevelPicker value={level} onChange={setLevel} />
          <div className="flex justify-end">
            <Button type="submit" disabled={!ok}>
              Continue
            </Button>
          </div>
        </form>
      </div>
      <DevStateSwitcher states={STATES} />
    </Page>
  );
}
