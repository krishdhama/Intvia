/** `/report/:id` (PNG page 04; FR-35-FR-40, FR-43, FR-44, FR-52). Mock report today. */
import { useState } from "react";
import { DevStateSwitcher, useDevState } from "../components/DevStateSwitcher";
import { DownloadIcon } from "../components/icons";
import { Heading, Page } from "../components/layout";
import { Button, Card, Notice, Spinner } from "../components/ui";
import { navigate } from "../lib/router";
import { mockReport } from "../mock/data";
import {
  BodyLanguageCard, ConfidenceChart, KeyFeedback, Questions, ScoreCard, SkillCoverage, StudyPlan, TopicMap, Transcript,
} from "../report/sections"; // prettier-ignore

const STATES = [
  "ready",
  "generating",
  "slow",
  "partial",
  "no_body",
  "no_narrative",
  "deleted",
  "delete_error",
] as const;

export default function ReportPage() {
  const state = useDevState(STATES, "ready");
  const [confirm, setConfirm] = useState(false);
  if (state === "generating" || state === "slow") {
    return (
      <Page>
        <Card className="mx-auto max-w-xl text-center">
          <Heading title="Writing your report" />
          <Spinner
            label={
              state === "slow"
                ? "Still writing your report…"
                : "This takes about a minute."
            }
          />
        </Card>
        <DevStateSwitcher states={STATES} />
      </Page>
    );
  }
  if (state === "deleted") {
    return (
      <Page>
        <Card className="mx-auto max-w-xl text-center">
          <Heading
            title="This report was deleted"
            sub="Reports are deleted after 24 hours, or when you delete them."
          />
          <Button onClick={() => navigate("/")}>Start a new interview</Button>
        </Card>
        <DevStateSwitcher states={STATES} />
      </Page>
    );
  }
  const r = {
    ...mockReport,
    header: { ...mockReport.header, ended_early: state === "partial" },
    ...(state === "no_body"
      ? { body_language: null, body_language_omitted_reason: "Camera was off" }
      : {}),
    ...(state === "no_narrative"
      ? { strengths: [], improvements: [], study_plan: [] }
      : {}),
  };
  const expires = new Date(r.expires_at ?? "").toLocaleString();
  return (
    <Page>
      <div className="flex items-start justify-between">
        <Heading
          title="Your interview report"
          sub="A summary of your performance, key feedback and a personalised study plan."
        />
        <Button
          variant="secondary"
          className="no-print"
          onClick={() => window.print()}
        >
          <DownloadIcon /> Download as PDF
        </Button>
      </div>
      {r.header.ended_early && (
        <Notice tone="warn">
          Interview ended early. This report covers the questions you answered.
        </Notice>
      )}
      {state === "delete_error" && (
        <Notice tone="danger">
          We couldn&apos;t delete your data. Please try again.
        </Notice>
      )}
      <p className="mt-2 text-sm text-muted">
        {r.header.role} · {r.header.level.toUpperCase()} ·{" "}
        {Math.round(r.header.duration_s / 60)} minutes · This report will be
        deleted at {expires}.
      </p>
      <div className="mt-6 grid grid-cols-2 gap-6">
        <ScoreCard r={r} />
        <div className="space-y-6">
          <KeyFeedback r={r} />
          <StudyPlan r={r} />
        </div>
        <TopicMap r={r} />
        <ConfidenceChart r={r} />
        <SkillCoverage r={r} />
        <BodyLanguageCard r={r} />
        <div className="col-span-2 space-y-6">
          <Questions r={r} />
          <Transcript r={r} />
        </div>
      </div>
      <div className="no-print mt-8 flex justify-end gap-3">
        {confirm ? (
          <>
            <span className="self-center text-sm">
              Delete this report and transcript now? This can&apos;t be undone.
            </span>
            <Button variant="secondary" onClick={() => setConfirm(false)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={() => navigate("/")}>
              Delete
            </Button>
          </>
        ) : (
          <Button variant="secondary" onClick={() => setConfirm(true)}>
            Delete my data now
          </Button>
        )}
      </div>
      <DevStateSwitcher states={STATES} />
    </Page>
  );
}
