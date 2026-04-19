"use client";

import { useEffect, useState } from "react";

/** Must stay in sync with ALLOWED_MODELS in backend/phishjams/ai/answer.py. */
export const MODEL_OPTIONS: { id: string; label: string; hint: string }[] = [
  { id: "gpt-5.4-mini", label: "GPT-5.4 mini", hint: "fast" },
  { id: "claude-haiku-4-5-20251001", label: "Claude Haiku 4.5", hint: "fast" },
  { id: "claude-sonnet-4-20250514", label: "Claude Sonnet 4", hint: "balanced" },
  { id: "gemini-2.5-flash", label: "Gemini 2.5 Flash", hint: "balanced" },
  { id: "claude-opus-4-7", label: "Claude Opus 4.7", hint: "deep · slow" },
];

const DEFAULT_MODEL = MODEL_OPTIONS[0].id;
const STORAGE_KEY = "phishjams.answerModel";

/** Read the persisted model, falling back to the default. */
export function loadSelectedModel(): string {
  if (typeof window === "undefined") return DEFAULT_MODEL;
  const stored = window.localStorage.getItem(STORAGE_KEY);
  if (stored && MODEL_OPTIONS.some((m) => m.id === stored)) return stored;
  return DEFAULT_MODEL;
}

export default function ModelSelector({
  value,
  onChange,
}: {
  value: string;
  onChange: (id: string) => void;
}) {
  // Avoid hydration mismatch: render the server default, then sync to localStorage.
  const [hydrated, setHydrated] = useState(false);
  useEffect(() => {
    setHydrated(true);
    const stored = loadSelectedModel();
    if (stored !== value) onChange(stored);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleChange = (id: string) => {
    window.localStorage.setItem(STORAGE_KEY, id);
    onChange(id);
  };

  const current = MODEL_OPTIONS.find((m) => m.id === value) ?? MODEL_OPTIONS[0];

  return (
    <label className="inline-flex items-center gap-2 text-sm text-gray-400">
      <span className="text-gray-500">Answer model:</span>
      <div className="relative">
        <select
          value={hydrated ? value : DEFAULT_MODEL}
          onChange={(e) => handleChange(e.target.value)}
          className="appearance-none bg-gray-900 border border-gray-700 rounded-md py-1 pl-2 pr-7 text-gray-200 text-sm hover:border-gray-600 focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          {MODEL_OPTIONS.map((m) => (
            <option key={m.id} value={m.id}>
              {m.label} · {m.hint}
            </option>
          ))}
        </select>
        <span
          aria-hidden
          className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 text-gray-500 text-xs"
        >
          ▾
        </span>
      </div>
      <span className="sr-only">Currently selected: {current.label}</span>
    </label>
  );
}
