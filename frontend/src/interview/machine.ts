/**
 * Interview-room state machine (TDD §6.1, v1.1 C8). Pure: the page dispatches events and
 * runs side effects (audio, timers, API calls) based on the resulting state.
 *
 * idle → speaking → listening_pre → answering → waiting → speaking …
 *                     │ (silence rung 1/2) → speaking(nudge) → listening_pre
 *                     └ (rung 3) → waiting
 * listening_pre | answering → typing → waiting (submit) | listening_pre (box closed)
 * any → paused (mic lost) | reconnecting (network) | closing → done; expired
 */
import type { Turn } from "../api/types";

export type RoomStatus =
  | "idle"
  | "speaking"
  | "listening_pre"
  | "answering"
  | "waiting"
  | "typing"
  | "paused"
  | "reconnecting"
  | "closing"
  | "done"
  | "expired";

export interface RoomState {
  status: RoomStatus;
  turn: Turn | null;
  silenceRung: 0 | 1 | 2 | 3;
  resumeTo: RoomStatus | null; // where paused/reconnecting/typing return to
  sttFallback: boolean;
  onDeviceSpeech: boolean;
}

export type RoomEvent =
  | { type: "TURN"; turn: Turn; sttFallback?: boolean }
  | { type: "PLAYBACK_ENDED" }
  | { type: "SPEECH_START" }
  | { type: "ANSWER_SENT" }
  | { type: "SILENCE_SENT"; rung: 1 | 2 | 3 }
  | { type: "TYPE_OPEN" }
  | { type: "TYPE_CLOSE" }
  | { type: "TYPED_SUBMIT" }
  | { type: "MIC_LOST" }
  | { type: "MIC_BACK" }
  | { type: "NETWORK_ERROR" }
  | { type: "NETWORK_OK" }
  | { type: "EXPIRED" };

export const initialRoom = (onDeviceSpeech: boolean): RoomState => ({
  status: "idle",
  turn: null,
  silenceRung: 0,
  resumeTo: null,
  sttFallback: false,
  onDeviceSpeech,
});

const LISTENING: RoomStatus[] = ["listening_pre", "answering"];

export function roomReducer(state: RoomState, event: RoomEvent): RoomState {
  if (state.status === "done" || state.status === "expired") return state;
  switch (event.type) {
    case "TURN": {
      const sttFallback = state.sttFallback || Boolean(event.sttFallback);
      const nudge = event.turn.kind === "nudge";
      const status = event.turn.done ? "closing" : "speaking";
      return {
        ...state,
        turn: event.turn,
        status,
        sttFallback,
        silenceRung: nudge ? state.silenceRung : 0,
        resumeTo: null,
      };
    }
    case "PLAYBACK_ENDED":
      if (state.status === "closing") return { ...state, status: "done" };
      if (state.status !== "speaking") return state;
      // A backchannel turn never interrupts the answer that is still being given.
      return {
        ...state,
        status:
          state.turn?.kind === "backchannel" ? "answering" : "listening_pre",
      };
    case "SPEECH_START":
      if (state.status === "speaking") return { ...state, status: "answering" }; // barge-in
      return state.status === "listening_pre"
        ? { ...state, status: "answering" }
        : state;
    case "ANSWER_SENT":
    case "TYPED_SUBMIT":
      return LISTENING.includes(state.status) || state.status === "typing"
        ? { ...state, status: "waiting", resumeTo: null }
        : state;
    case "SILENCE_SENT":
      if (state.status !== "listening_pre") return state;
      return {
        ...state,
        silenceRung: event.rung,
        status: event.rung === 3 ? "waiting" : "listening_pre",
      };
    case "TYPE_OPEN":
      return LISTENING.includes(state.status)
        ? { ...state, status: "typing", resumeTo: state.status }
        : state;
    case "TYPE_CLOSE":
      return state.status === "typing"
        ? { ...state, status: "listening_pre", resumeTo: null }
        : state;
    case "MIC_LOST":
      // Without a mic the typed box is the way to answer (FR-51).
      return LISTENING.includes(state.status)
        ? { ...state, status: "typing", resumeTo: state.status }
        : state;
    case "MIC_BACK":
      return state;
    case "NETWORK_ERROR":
      return state.status === "reconnecting"
        ? state
        : { ...state, status: "reconnecting", resumeTo: state.status };
    case "NETWORK_OK":
      return state.status === "reconnecting"
        ? { ...state, status: state.resumeTo ?? "waiting", resumeTo: null }
        : state;
    case "EXPIRED":
      return { ...state, status: "expired" };
  }
}

/** The typed box opens by itself when speech cannot be captured or transcribed (C8). */
export function needsTypedBox(state: RoomState): boolean {
  return state.sttFallback && !state.onDeviceSpeech;
}
