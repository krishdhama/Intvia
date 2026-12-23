/** Report sections (TDD §6.4, FR-38). Every number comes from the Report JSON. */
import type { Report } from "../api/types";
import { BookIcon, TargetIcon } from "../components/icons";
import { Card, ScoreBar } from "../components/ui";
import { tokens } from "../styles/tokens";

const DIM_LABEL: Record<string, string> = {
  correctness: "Technical correctness",
  depth: "Depth",
  problem_solving: "Problem solving",
  communication: "Communication",
  ownership: "Ownership",
};
const pct = (x: number | null) =>
  x === null ? "—" : `${Math.round(100 * x)}%`;

export function ScoreCard({ r }: { r: Report }) {
  return (
    <Card>
      <p className="text-sm font-medium">Overall score</p>
      <p className="mt-1 font-serif text-5xl font-semibold text-ink">
        {r.header.overall_score}{" "}
        <span className="text-2xl text-muted">/ 100</span>
      </p>
      <p className="mt-1 text-sm font-medium text-brand">{r.header.label}</p>
      <div className="my-4 h-2.5 rounded-full bg-line">
        <div
          className="h-2.5 rounded-full bg-primary"
          style={{ width: `${r.header.overall_score}%` }}
        />
      </div>
      {r.dimensions.map((d) => (
        <ScoreBar
          key={d.name}
          label={DIM_LABEL[d.name] ?? d.name}
          value={d.score_1_5}
          max={5}
        />
      ))}
    </Card>
  );
}

export function KeyFeedback({ r }: { r: Report }) {
  return (
    <Card
      title={
        <span className="flex items-center gap-2">
          <TargetIcon /> Key feedback
        </span>
      }
    >
      <h3 className="text-sm font-medium">Strengths</h3>
      <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
        {r.strengths.map((s) => (
          <li key={s.point}>
            {s.point}
            {s.quote && (
              <span className="text-muted"> — &ldquo;{s.quote}&rdquo;</span>
            )}
          </li>
        ))}
      </ul>
      <h3 className="mt-4 text-sm font-medium">To improve</h3>
      <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
        {r.improvements.map((s) => (
          <li key={s.point}>
            {s.point}
            {s.quote && (
              <span className="text-muted"> — &ldquo;{s.quote}&rdquo;</span>
            )}
          </li>
        ))}
      </ul>
      {r.strengths.length === 0 && (
        <p className="text-sm text-muted">
          Narrative unavailable for this report.
        </p>
      )}
    </Card>
  );
}

export function StudyPlan({ r }: { r: Report }) {
  return (
    <Card
      title={
        <span className="flex items-center gap-2">
          <BookIcon /> Study plan
        </span>
      }
    >
      {!r.study_plan.length && (
        <p className="text-muted">
          No practice items were generated for this report.
        </p>
      )}
      <ol className="space-y-2 text-sm">
        {r.study_plan.map((s) => (
          <li key={s.topic}>
            <strong>
              {s.priority}. {s.topic}
            </strong>{" "}
            — {s.what_to_practice}
          </li>
        ))}
      </ol>
    </Card>
  );
}

export function TopicMap({ r }: { r: Report }) {
  return (
    <Card title="Topic map">
      <table className="w-full text-left text-sm">
        <thead className="text-muted">
          <tr>
            <th className="py-1">Topic</th>
            <th>Deepest level</th>
            <th>Knowledge</th>
            <th>Confidence</th>
            <th>Outcome</th>
          </tr>
        </thead>
        <tbody>
          {r.topic_map.map((t) => (
            <tr key={t.topic} className="border-t border-line">
              <td className="py-1.5">{t.topic.replaceAll("_", " ")}</td>
              <td>{t.deepest_rung || "—"}</td>
              <td>{pct(t.knowledge)}</td>
              <td>{pct(t.confidence)}</td>
              <td>{t.outcome.replace("_", " ")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

/** Confidence over time as an inline SVG; nudged answers are marked with dots (TDD §6.4). */
export function ConfidenceChart({ r }: { r: Report }) {
  const pts = r.confidence_series;
  const W = 520,
    H = 140,
    end = Math.max(1800, ...pts.map((p) => p.t));
  const x = (t: number) => 30 + (t / end) * (W - 40);
  const y = (c: number) => H - 20 - c * (H - 40);
  const path = pts
    .map((p, i) => `${i ? "L" : "M"}${x(p.t).toFixed(1)},${y(p.C).toFixed(1)}`)
    .join(" ");
  return (
    <Card title="Confidence during the interview">
      {pts.length === 0 ? (
        <p className="text-muted">
          No confidence measurements for this session.
        </p>
      ) : (
        <svg
          viewBox={`0 0 ${W} ${H}`}
          className="w-full"
          role="img"
          aria-label={`Confidence across ${pts.length} answers; dots mark answers that needed nudges`}
        >
          <line x1="30" x2={W - 10} y1={y(0)} y2={y(0)} stroke={tokens.line} />
          <line
            x1="30"
            x2={W - 10}
            y1={y(1)}
            y2={y(1)}
            stroke={tokens.line}
            strokeDasharray="4 4"
          />
          <path d={path} fill="none" stroke={tokens.primary} strokeWidth="2" />
          {pts
            .filter((p) => p.nudges > 0)
            .map((p) => (
              <circle
                key={p.t}
                cx={x(p.t)}
                cy={y(p.C)}
                r="4"
                fill={tokens.danger}
              />
            ))}
          <text x="0" y={y(1) + 4} fontSize="10" fill={tokens.muted}>
            100%
          </text>
          <text x="0" y={y(0) + 4} fontSize="10" fill={tokens.muted}>
            0%
          </text>
        </svg>
      )}
    </Card>
  );
}

export function SkillCoverage({ r }: { r: Report }) {
  const label = {
    demonstrated: "Demonstrated",
    partial: "Partly shown",
    not_shown: "Not shown",
  };
  return (
    <Card title="Skill coverage">
      <ul className="grid grid-cols-2 gap-2 text-sm">
        {r.skill_coverage.map((s) => (
          <li key={s.skill}>
            <strong>{s.skill}</strong>: {label[s.status]}
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function Questions({ r }: { r: Report }) {
  return (
    <Card title="Questions">
      <ol className="space-y-3 text-sm">
        {r.questions.map((q, i) => (
          <li
            key={i}
            className="border-t border-line pt-3 first:border-0 first:pt-0"
          >
            <p className="font-medium">{q.question}</p>
            <p className="text-muted">
              {q.skipped ? "Skipped" : q.answer_summary}
              {q.rating !== null && <> · rating {q.rating.toFixed(1)} / 5</>}
            </p>
            {q.missing_points.length > 0 && (
              <p className="text-muted">
                Missing: {q.missing_points.join("; ")}
              </p>
            )}
          </li>
        ))}
      </ol>
    </Card>
  );
}

export function BodyLanguageCard({ r }: { r: Report }) {
  const b = r.body_language;
  return (
    <Card title="Body language">
      {b === null ? (
        <p className="text-sm text-muted">
          {r.body_language_omitted_reason ||
            "No body-language measurements were supplied."}
        </p>
      ) : (
        <>
          <ul className="grid grid-cols-2 gap-2 text-sm">
            <li>Face in frame: {b.face_in_frame_pct}%</li>
            <li>Eye contact: {b.eye_contact_pct}%</li>
            <li>Look-aways: {b.look_away_events}</li>
            <li>Head movement: {b.head_movement}</li>
            <li>Posture: {b.posture}</li>
          </ul>
          <ul className="mt-3 list-disc pl-5 text-sm">
            {b.tips.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-muted">{b.disclaimer}</p>
        </>
      )}
    </Card>
  );
}

export function Transcript({ r }: { r: Report }) {
  return (
    <Card title="Transcript">
      <details open className="text-sm">
        <summary className="no-print cursor-pointer text-primary">Show transcript</summary>
        <ol className="mt-3 space-y-2">
          {r.transcript.map((l, i) => (
            <li key={i}><span className="font-medium">{l.speaker === "interviewer" ? "Interviewer" : "You"}:</span> {l.text || <em className="text-muted">({l.event})</em>}</li>
          ))}
        </ol>
      </details>
    </Card>
  );
} // prettier-ignore
