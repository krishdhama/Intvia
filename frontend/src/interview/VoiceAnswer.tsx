import { useEffect, useRef, useState } from "react";
import { Button, Notice } from "../components/ui";

export default function VoiceAnswer({
  disabled,
  onChange,
}: {
  disabled: boolean;
  onChange: (clip: Blob | null) => void;
}) {
  const recorder = useRef<MediaRecorder | null>(null);
  const live = useRef(false);
  const [mode, setMode] = useState<"idle" | "asking" | "recording" | "ready">(
    "idle",
  );
  const [error, setError] = useState("");
  useEffect(() => {
    live.current = true;
    return () => {
      live.current = false;
      const r = recorder.current;
      if (r && r.state !== "inactive") r.stop();
      r?.stream.getTracks().forEach((track) => track.stop());
    };
  }, []);
  async function record() {
    setMode("asking");
    setError("");
    onChange(null);
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!live.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      const r = new MediaRecorder(stream, { audioBitsPerSecond: 64000 });
      recorder.current = r;
      const parts: BlobPart[] = [];
      r.ondataavailable = (e) => {
        if (e.data.size) parts.push(e.data);
      };
      r.start(1000);
      const timer = setTimeout(() => {
        if (r.state === "recording") r.stop();
      }, 180000);
      r.onstop = () => {
        clearTimeout(timer);
        r.stream.getTracks().forEach((track) => track.stop());
        if (!live.current) return;
        const blob = new Blob(parts, { type: r.mimeType });
        if (!blob.size || blob.size > 5242880) {
          setError("Record a shorter answer or type it below.");
          setMode("idle");
          return;
        }
        onChange(blob);
        setMode("ready");
      };
      setMode("recording");
    } catch {
      stream?.getTracks().forEach((track) => track.stop());
      if (live.current) {
        setMode("idle");
        setError("Microphone unavailable. You can type your answer below.");
      }
    }
  }
  return (
    <div className="space-y-2">
      {error && <Notice tone="warn">{error}</Notice>}
      {mode === "ready" ? (
        <>
          <p role="status">Recording ready to send.</p>
          <Button
            disabled={disabled}
            variant="secondary"
            onClick={() => {
              onChange(null);
              setMode("idle");
            }}
          >
            Discard recording
          </Button>
        </>
      ) : (
        <Button
          disabled={disabled || mode === "asking"}
          variant="secondary"
          onClick={() =>
            mode === "recording" ? recorder.current?.stop() : void record()
          }
        >
          {mode === "recording"
            ? "Stop recording"
            : mode === "asking"
              ? "Waiting for microphone..."
              : "Record answer"}
        </Button>
      )}
    </div>
  );
}
