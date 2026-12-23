/** `/report/:id` (PNG page 04; FR-35-FR-40, FR-43, FR-44, FR-52). Mock report today. */
import { ApiError, Client, savedSession, forgetSession } from "../api/client";
import type { Report } from "../api/types";
import { useEffect, useState } from "react";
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

const client = new Client();

export default function ReportPage({ id }: { id: string }) {
  return import.meta.env.DEV && id === "demo" ? (
    <PreviewReport />
  ) : (
    <LiveReport id={id} />
  );
}

function LiveReport({ id }: { id: string }) {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [missing, setMissing] = useState(false);
  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const result = await client.report(id);
        if (!active) return;
        if (result) setReport(result);
        else timer = setTimeout(poll, 1500);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 404) setMissing(true);
        else
          setError(
            err instanceof ApiError
              ? err.message
              : "Could not load the report.",
          );
      }
    }
    void poll();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [id, attempt]);
  if (report) return <ReportDetails r={report} id={id} />;
  return (
    <Page>
      <Card className="mx-auto max-w-xl space-y-4">
        {missing ? (
          <>
            <Heading
              title="Report unavailable"
              sub="The report may have expired or been deleted."
            />
            <Button onClick={() => navigate("/")}>Go home</Button>
          </>
        ) : error ? (
          <>
            <Notice tone="danger">{error}</Notice>
            <Button
              onClick={() => {
                setError("");
                setAttempt((n) => n + 1);
              }}
            >
              Try again
            </Button>
          </>
        ) : (
          <>
            <Heading title="Writing your report" />
            <Spinner label="Preparing your scores and feedback..." />
          </>
        )}
      </Card>
    </Page>
  );
}

function PreviewReport() {
  const state = useDevState(STATES, "ready");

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
  return <ReportDetails r={r} previewError={state === "delete_error"} />;
}

function ReportDetails({
  r,
  id,
  previewError,
}: {
  r: Report;
  id?: string;
  previewError?: boolean;
}) {
  const [confirm, setConfirm] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(false);
  async function remove() {
    setDeleting(true);
    setDeleteError(false);
    try {
      if (id) {
        try {
          await client.remove(id);
        } catch (err) {
          if (!(err instanceof ApiError && err.status === 404)) throw err;
        }
        if (savedSession() === id) forgetSession();
      }
      navigate("/", true);
    } catch {
      setDeleteError(true);
      setDeleting(false);
    }
  }
  const expires = r.expires_at ? new Date(r.expires_at).toLocaleString() : null;
  const firstTask = [...r.study_plan].sort(
    (a, b) => a.priority - b.priority,
  )[0];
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
          <DownloadIcon /> Print / save PDF
        </Button>
      </div>
      {r.header.ended_early && (
        <Notice tone="warn">
          Interview ended early. This report covers the questions you answered.
        </Notice>
      )}
      {(deleteError || previewError) && (
        <Notice tone="danger">
          We couldn&apos;t delete your data. Please try again.
        </Notice>
      )}
      <p className="mt-2 text-sm text-muted">
        {r.header.role} · {r.header.level.toUpperCase()} ·{" "}
        {Math.round(r.header.duration_s / 60)} minutes
        {expires && <> · Expires {expires}</>}.
      </p>
      <div className="mt-6 grid grid-cols-2 gap-6">
        <ScoreCard r={r} />
        <div className="space-y-6">
          {firstTask && (
            <section className="practice-focus">
              <small>Practice next</small>
              <h2>{firstTask.topic}</h2>
              <p>{firstTask.what_to_practice}</p>
            </section>
          )}
          <KeyFeedback r={r} />
        </div>
        <TopicMap r={r} />
        <ConfidenceChart r={r} />
        <SkillCoverage r={r} />
        <BodyLanguageCard r={r} />
        <div className="col-span-2 space-y-6">
          <StudyPlan r={r} />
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
            <Button
              variant="secondary"
              disabled={deleting}
              onClick={() => setConfirm(false)}
            >
              Cancel
            </Button>
            <Button variant="danger" disabled={deleting} onClick={remove}>
              Delete
            </Button>
          </>
        ) : (
          <Button variant="secondary" onClick={() => setConfirm(true)}>
            Delete my data now
          </Button>
        )}
      </div>
      {!id && <DevStateSwitcher states={STATES} />}
    </Page>
  );
}
