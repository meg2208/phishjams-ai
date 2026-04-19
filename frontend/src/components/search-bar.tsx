"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";

export default function SearchBar({
  initialQuery = "",
  size = "large",
}: {
  initialQuery?: string;
  size?: "large" | "small";
}) {
  const [query, setQuery] = useState(initialQuery);
  const router = useRouter();
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-grow the textarea so long queries wrap instead of getting cut off.
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [query]);

  const submit = () => {
    const q = query.trim();
    if (!q) return;
    // If the user re-submits the same query that's already in the URL, append a
    // nonce so the effect deps change and the results refetch. Keeps URLs clean
    // for fresh searches.
    const currentQ = new URL(window.location.href).searchParams.get("q");
    const url =
      currentQ === q
        ? `/search?q=${encodeURIComponent(q)}&r=${Date.now()}`
        : `/search?q=${encodeURIComponent(q)}`;
    router.push(url);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submit();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  };

  const isLarge = size === "large";

  return (
    <form onSubmit={handleSubmit} className="w-full max-w-2xl mx-auto">
      <div className="relative">
        <textarea
          ref={textareaRef}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder='Try "best Ghost 1997"'
          rows={1}
          className={`w-full bg-gray-900 border border-gray-700 rounded-xl text-gray-100 placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none overflow-hidden leading-snug ${
            isLarge ? "pl-6 pr-28 py-4 text-lg" : "pl-4 pr-20 py-3 text-base"
          }`}
        />
        <button
          type="submit"
          className={`absolute right-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg font-medium transition-colors ${
            isLarge
              ? "top-2 px-6 py-2 text-base"
              : "top-1.5 px-4 py-1.5 text-sm"
          }`}
        >
          Search
        </button>
      </div>
    </form>
  );
}
