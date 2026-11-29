/** Mock data for every page state (no backend needed in development). Fictional content. */
import type { Report, Turn } from "../api/types";

export const mockPlan = {
  think_time_s: 12,
  nudge1_text: "Take your time; thinking out loud is fine.",
  nudge2_text: "In simple terms: how do you keep cached product data fresh?",
  move_on_text: "No problem, let's look at something else.",
  nudge_gap_s: 12,
  midanswer_backchannel_s: 5,
  end_of_turn_pause_s: 2.5,
  eot_check_s: 1.5,
  max_answer_s: 180,
};

export const mockTurn: Turn = {
  text: "You said you cached receipts in Redis for five minutes. How did you stop users seeing a stale total after a refund?",
  audio_mp3_b64: null,
  kind: "follow_up",
  silence_plan: mockPlan,
  remaining_s: 1752,
  done: false,
};

export const mockReport: Report = {
  header: { role: "Backend Software Engineer (SDE-1)", level: "sde1", date: "2026-11-29", duration_s: 1740, overall_score: 72, label: "Almost there", ended_early: false },
  dimensions: [
    { name: "correctness", score_1_5: 3.9, weight: 0.3, justification: "Accurate on caching and REST; one slip on index column order." },
    { name: "depth", score_1_5: 3.4, weight: 0.25, justification: "Explained mechanisms well; trade-offs were named but not weighed." },
    { name: "problem_solving", score_1_5: 3.6, weight: 0.15, justification: "Structured debugging approach when prompted." },
    { name: "communication", score_1_5: 3.8, weight: 0.15, justification: "Clear and calm; a few long pauses on the indexing question." },
    { name: "ownership", score_1_5: 4.2, weight: 0.15, justification: "Owned the receipt-cache decisions with numbers." },
  ],
  topic_map: [
    { topic: "caching", deepest_rung: 3, knowledge: 0.78, confidence: 0.72, outcome: "mastered" },
    { topic: "rest_api_design", deepest_rung: 2, knowledge: 0.66, confidence: 0.7, outcome: "solid" },
    { topic: "database_indexing", deepest_rung: 1, knowledge: 0.38, confidence: 0.55, outcome: "struggling" },
    { topic: "testing", deepest_rung: 2, knowledge: 0.61, confidence: 0.64, outcome: "solid" },
    { topic: "kubernetes", deepest_rung: 0, knowledge: null, confidence: null, outcome: "not_reached" },
  ],
  confidence_series: [
    { t: 240, C: 0.62, nudges: 0 }, { t: 420, C: 0.7, nudges: 0 }, { t: 610, C: 0.74, nudges: 0 },
    { t: 840, C: 0.41, nudges: 2 }, { t: 1010, C: 0.55, nudges: 1 }, { t: 1260, C: 0.68, nudges: 0 },
    { t: 1480, C: 0.71, nudges: 0 },
  ],
  skill_coverage: [
    { skill: "Redis", status: "demonstrated" }, { skill: "REST", status: "demonstrated" },
    { skill: "Postgres", status: "partial" }, { skill: "Docker", status: "not_shown" },
  ],
  questions: [
    { question: "Walk me through how you'd keep cached product details fresh.", move: "SWITCH", answer_summary: "Delete on write plus a TTL safety net.", rating: 4.2, missing_points: [], skipped: false },
    { question: "You said a slow read can put old data back. How would you stop that?", move: "DEEPEN", answer_summary: "Versioned keys for hot products.", rating: 3.8, missing_points: ["single-flight on misses"], skipped: false },
    { question: "Which index would you add for a filter on status sorted by created_at?", move: "SWITCH", answer_summary: "No answer.", rating: 1, missing_points: ["composite (status, created_at)", "EXPLAIN ANALYZE"], skipped: false },
    { question: "How would you test a function that calls a payment API?", move: "SWITCH", answer_summary: "", rating: null, missing_points: [], skipped: true },
  ],
  strengths: [
    { point: "Explains cache invalidation clearly", quote: "I delete the key after the write commits" },
    { point: "Backs claims with numbers", quote: "about 900 reads a second at peak" },
    { point: "Owns past decisions", quote: "I changed the key to the receipt ID" },
  ],
  improvements: [
    { point: "Index design for filter plus sort", quote: "" },
    { point: "Weigh trade-offs, not just name them", quote: "there are some trade-offs" },
    { point: "Testing external dependencies", quote: "" },
  ],
  study_plan: [
    { topic: "Composite indexes", what_to_practice: "Design indexes for filter + sort queries and read EXPLAIN output.", priority: 1 },
    { topic: "Cache stampedes", what_to_practice: "Explain single-flight and stale-while-revalidate.", priority: 2 },
    { topic: "Test doubles", what_to_practice: "Mock vs stub vs fake for an HTTP client.", priority: 3 },
    { topic: "REST status codes", what_to_practice: "Pick codes for conflict and validation errors.", priority: 4 },
    { topic: "Explaining trade-offs", what_to_practice: "Answer with option, cost, and when you'd pick it.", priority: 5 },
  ],
  body_language: {
    face_in_frame_pct: 96.2, eye_contact_pct: 58.4, look_away_events: 6, head_movement: "moderate", posture: "stable",
    expression_mix: { neutral: 0.78, positive: 0.15, tense: 0.07 },
    tips: ["Pausing to think is fine; try bringing your eyes back to the camera as you answer.", "Light your face from the front so the camera sees you clearly."],
    disclaimer: "Approximate; depends on lighting and camera position.",
  },
  body_language_omitted_reason: null,
  transcript: [
    { t: 0, speaker: "interviewer", text: "Hi, thanks for joining. To start, walk me through your background.", event: null },
    { t: 95, speaker: "candidate", text: "I'm a backend engineer at a payments startup…", event: null },
    { t: 820, speaker: "candidate", text: "", event: "silence pre_answer 1" },
  ],
  created_at: "2026-11-29T10:30:00Z",
  expires_at: "2026-11-30T10:30:00Z",
}; // prettier-ignore
