/**
 * API types, hand-written from TDD §5 (docs/openapi.json lives on phase/P5-api; regenerate
 * from it once branches merge). Never contains key points (FR-17).
 */
export type Level = "intern" | "sde1" | "sde2";
export type TurnKind =
  | "greeting"
  | "question"
  | "follow_up"
  | "nudge"
  | "backchannel"
  | "bridge"
  | "closing";
export type SessionStatus =
  "preparing" | "ready" | "in_progress" | "reporting" | "done" | "failed";
export type ErrorCode =
  | "invalid_file_type"
  | "file_too_large"
  | "jd_too_short"
  | "invalid_level"
  | "invalid_event"
  | "audio_too_large"
  | "active_session_exists"
  | "invalid_state"
  | "session_expired"
  | "session_not_found"
  | "quota_exhausted"
  | "ip_daily_limit"
  | "provider_unavailable"
  | "internal_error";
export type FailureCode =
  | "resume_unreadable"
  | "unsupported_role"
  | "provider_unavailable"
  | "session_expired";

export interface SilencePlan {
  think_time_s: number;
  nudge1_text: string;
  nudge2_text: string;
  move_on_text: string;
  nudge_gap_s: number;
  midanswer_backchannel_s: number;
  end_of_turn_pause_s: number;
  eot_check_s: number;
  max_answer_s: number;
}

export interface Turn {
  text: string;
  audio_mp3_b64: string | null;
  kind: TurnKind;
  silence_plan: SilencePlan | null;
  remaining_s: number;
  done: boolean;
}

export interface Health {
  status: "ok";
  quota_remaining: number;
}

export interface SessionInfo {
  opening_question?: string | null;
  status: SessionStatus;
  remaining_s: number;
  error_code: FailureCode | null;
  warning: "resume_not_software" | null;
}

export interface EventResult {
  transcript: string | null;
  turn: Turn;
  remaining_s: number;
  done: boolean;
  stt_fallback: boolean;
}

export interface SpeechSegment {
  start_ts: number;
  end_ts: number;
}

export interface SpeechTimeline {
  question_end_ts: number;
  first_speech_ts: number | null;
  segments: SpeechSegment[];
  pauses: number[];
}

export interface BodyLanguage {
  face_in_frame_pct: number;
  eye_contact_pct: number;
  look_away_events: number;
  head_movement: "low" | "moderate" | "high";
  posture: "stable" | "some shifting" | "frequent shifting";
  expression_mix: Record<string, number>;
  tips: string[];
  disclaimer: string;
}

export interface Report {
  header: {
    role: string;
    level: Level;
    date: string;
    duration_s: number;
    overall_score: number;
    label: "Ready" | "Almost there" | "Needs practice";
    ended_early: boolean;
  };
  dimensions: {
    name: string;
    score_1_5: number;
    weight: number;
    justification: string;
  }[];
  topic_map: {
    topic: string;
    deepest_rung: number;
    knowledge: number | null;
    confidence: number | null;
    outcome: "mastered" | "solid" | "struggling" | "not_reached";
  }[];
  confidence_series: { t: number; C: number; nudges: number }[];
  skill_coverage: {
    skill: string;
    status: "demonstrated" | "partial" | "not_shown";
  }[];
  questions: {
    question: string;
    move: string | null;
    answer_summary: string;
    rating: number | null;
    missing_points: string[];
    skipped: boolean;
  }[];
  strengths: { point: string; quote: string }[];
  improvements: { point: string; quote: string }[];
  study_plan: { topic: string; what_to_practice: string; priority: number }[];
  body_language: BodyLanguage | null;
  body_language_omitted_reason: string | null;
  transcript: {
    t: number;
    speaker: "interviewer" | "candidate";
    text: string;
    event: string | null;
  }[];
  created_at?: string;
  expires_at?: string;
}
