"use client";

import { useRouter } from "next/navigation";
import type { SearchResult } from "@/lib/api";

function formatDuration(seconds: number | null): string {
  if (!seconds) return "";
  const min = Math.floor(seconds / 60);
  const sec = seconds % 60;
  return `${min}:${sec.toString().padStart(2, "0")}`;
}

export default function ResultCard({
  result,
  index,
}: {
  result: SearchResult;
  index: number;
}) {
  const router = useRouter();
  const duration = formatDuration(result.duration);

  return (
    <div
      id={`result-${index}`}
      className="bg-gray-900 border border-gray-800 rounded-lg p-4 hover:border-gray-600 transition-colors"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            {result.show_date ? (
              <a
                href={`/shows/${result.show_date}`}
                className="text-base font-semibold text-gray-100 hover:text-blue-300 transition-colors"
              >
                {result.song_name || result.title.split(" — ")[0]}
              </a>
            ) : (
              <h3 className="text-base font-semibold text-gray-100">
                {result.song_name || result.title.split(" — ")[0]}
              </h3>
            )}
            {result.is_jamchart && (
              <span className="px-2 py-0.5 bg-amber-900/50 text-amber-300 text-xs rounded-full font-medium">
                Jam Chart
              </span>
            )}
            {duration && (
              <span className="text-sm text-gray-400 font-mono">
                {duration}
              </span>
            )}
          </div>

          <p className="text-sm text-gray-400 mt-1">
            {result.show_date} &middot; {result.venue}
          </p>

          {result.tags && result.tags.length > 0 && (
            <div className="flex gap-1.5 mt-2 flex-wrap">
              {result.tags.map((tag) => (
                <span
                  key={tag}
                  className="px-2 py-0.5 bg-gray-800 text-gray-300 text-xs rounded-full"
                >
                  {tag}
                </span>
              ))}
            </div>
          )}

          <p className="text-sm text-gray-500 mt-2 line-clamp-2">
            {result.snippet.split("\n").slice(0, 2).join(" ")}
          </p>
        </div>

        <div className="flex flex-col items-end gap-2 shrink-0">
          {result.era && (
            <span className="text-xs text-gray-500">{result.era}</span>
          )}
          <button
            onClick={() =>
              router.push(`/search?similar=${encodeURIComponent(result.id)}`)
            }
            className="text-xs text-purple-400 hover:text-purple-300 whitespace-nowrap cursor-pointer"
          >
            More like this
          </button>
          {result.has_recording && result.show_date && (
            <a
              href={
                result.song_name
                  ? `https://phish.in/${result.show_date}/${result.song_name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/-+$/, "")}`
                  : `https://phish.in/${result.show_date}`
              }
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-blue-400 hover:text-blue-300 whitespace-nowrap"
            >
              Listen
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
