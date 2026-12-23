/** ResumeDropzone, JdTextarea and LevelPicker (design PNG page 02; FR-02-FR-04). */
import { useId, useState, type DragEvent } from "react";
import type { Level } from "../api/types";
import { UploadIcon } from "../components/icons";
import { LEVELS, MIN_JD_CHARS, jdRemaining, resumeError } from "./validate";

export function ResumeDropzone({
  file,
  onFile,
}: {
  file: File | null;
  onFile: (f: File | null) => void;
}) {
  const id = useId();
  const [over, setOver] = useState(false);
  const error = file ? resumeError(file) : null;
  const drop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    const f = e.dataTransfer.files[0];
    if (f) onFile(f);
  };
  return (
    <div>
      <label htmlFor={id} className="mb-2 block font-medium">
        Upload your resume
      </label>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={drop}
        className={`flex items-center justify-center gap-4 rounded-[6px] border border-dashed px-6 py-6 text-sm ${
          over ? "border-primary bg-primary-soft" : "border-muted/60 bg-surface"
        }`}
      >
        <UploadIcon width={24} height={24} />
        <div>
          <p>
            {file ? (
              <strong>{file.name}</strong>
            ) : (
              "Drag and drop your resume here, or "
            )}
            <label
              htmlFor={id}
              className="cursor-pointer text-primary underline"
            >
              {file ? " change" : "browse"}
            </label>
          </p>
          <p className="text-xs text-muted">PDF or DOCX, up to 5 MB</p>
        </div>
        <input
          id={id}
          type="file"
          accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          className="sr-only"
          onChange={(e) => {
            const next = e.target.files?.[0];
            if (next) onFile(next);
            e.target.value = "";
          }}
        />
      </div>
      {file && (
        <div className="file-state">
          <span>
            {error
              ? "File needs attention"
              : "Selected locally · ready to review"}
          </span>
          <button type="button" onClick={() => onFile(null)}>
            Remove file
          </button>
        </div>
      )}
      {error === "type" && (
        <p role="alert" className="mt-2 text-sm text-danger">
          Please upload a PDF or DOCX file.
        </p>
      )}
      {error === "size" && (
        <p role="alert" className="mt-2 text-sm text-danger">
          That file is over 5 MB. Please upload a smaller one.
        </p>
      )}
    </div>
  );
}

export function JdTextarea({
  value,
  onChange,
}: {
  value: string;
  onChange: (v: string) => void;
}) {
  const id = useId();
  const left = jdRemaining(value);
  return (
    <div>
      <label htmlFor={id} className="mb-2 block font-medium">
        Job description
      </label>
      <textarea
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        rows={5}
        placeholder="Paste the role description, required skills, or key responsibilities…"
        aria-describedby={`${id}-count`}
        className="w-full rounded-[6px] border border-line bg-surface p-3 text-sm placeholder:text-muted"
      />
      <p
        id={`${id}-count`}
        className="mt-1 text-right text-xs text-muted"
        aria-live="polite"
      >
        {left > 0
          ? `${left} more characters needed (minimum ${MIN_JD_CHARS})`
          : `${value.trim().length} characters`}
      </p>
    </div>
  );
}

export function LevelPicker({
  value,
  onChange,
}: {
  value: Level | null;
  onChange: (l: Level) => void;
}) {
  return (
    <fieldset>
      <legend className="mb-2 font-medium">Interview level</legend>
      <div role="radiogroup" className="grid grid-cols-3 gap-3">
        {LEVELS.map((l) => {
          const on = value === l.id;
          return (
            <label
              key={l.id}
              className={`flex cursor-pointer gap-3 rounded-[10px] border p-4 text-sm ${
                on
                  ? "border-[1.5px] border-primary bg-primary-soft"
                  : "border-line bg-surface"
              }`}
            >
              <input
                type="radio"
                name="level"
                value={l.id}
                checked={on}
                onChange={() => onChange(l.id)}
                className="mt-1 accent-primary"
              />
              <span>
                <span className="block font-semibold">{l.label}</span>
                <span className="text-muted">{l.description}</span>
              </span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
