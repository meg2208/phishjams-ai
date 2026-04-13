"use client";

import { useState } from "react";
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

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) {
      router.push(`/search?q=${encodeURIComponent(query.trim())}`);
    }
  };

  const isLarge = size === "large";

  return (
    <form onSubmit={handleSubmit} className="w-full max-w-2xl mx-auto">
      <div className="relative">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder='Try: "best Ghost 1997" or "dark ambient jams"'
          className={`w-full bg-gray-900 border border-gray-700 rounded-xl text-gray-100 placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent ${
            isLarge ? "px-6 py-4 text-lg" : "px-4 py-3 text-base"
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
