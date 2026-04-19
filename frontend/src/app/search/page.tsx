"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState, Suspense } from "react";
import SearchBar from "@/components/search-bar";
import AIAnswer from "@/components/ai-answer";
import ModelSelector, { loadSelectedModel } from "@/components/model-selector";
import ResultCard from "@/components/result-card";
import {
  askAndSearch,
  findSimilar,
  type UnifiedResponse,
} from "@/lib/api";

function SearchContent() {
  const searchParams = useSearchParams();
  const query = searchParams.get("q") || "";
  const similarId = searchParams.get("similar") || "";
  // Refresh nonce set by SearchBar when the user re-submits the same query.
  const refreshNonce = searchParams.get("r") || "";

  const [data, setData] = useState<UnifiedResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [model, setModel] = useState<string>(loadSelectedModel());

  useEffect(() => {
    if (!query && !similarId) return;

    setIsLoading(true);
    setError(null);
    setData(null);

    if (similarId) {
      // "More Like This" mode — similarity search, no AI answer
      findSimilar(similarId)
        .then((response) => {
          setData({
            question: response.query,
            resolved_query: response.resolved_query,
            results: response.results,
            answer: null,
            citations: [],
            metadata: {},
          });
          setIsLoading(false);
        })
        .catch((err) => {
          setError(err.message);
          setIsLoading(false);
        });
    } else {
      askAndSearch(query, model)
        .then((response) => {
          setData(response);
          setIsLoading(false);
        })
        .catch((err) => {
          setError(err.message);
          setIsLoading(false);
        });
    }
    // Model changes apply to the *next* explicit search, not this fetch —
    // we omit it from deps on purpose.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query, similarId, refreshNonce]);

  if (!query && !similarId) {
    return (
      <div className="text-center py-20 text-gray-500">
        Enter a search query to get started.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Model selector — persists to localStorage, applies to next search */}
      <div className="flex justify-end">
        <ModelSelector value={model} onChange={setModel} />
      </div>

      {/* "More Like This" header when in similarity mode */}
      {similarId && data && (() => {
        // Extract vibe tags from the source title's matching results
        const sourceTags = data.results
          .flatMap((r) => r.tags || [])
          .filter((t) => !["Jamcharts", "SBD", "RMSTR", "Debut", "CUT", "Bustout"].includes(t));
        const uniqueTags = [...new Set(sourceTags)].slice(0, 6);

        return (
          <div className="bg-gray-900 border border-gray-700 rounded-xl p-5">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-sm font-medium text-gray-400">More Like This</span>
            </div>
            <p className="text-xl font-semibold text-gray-100 mb-2">
              {data.resolved_query}
            </p>
            {uniqueTags.length > 0 && (
              <div className="flex gap-1.5 flex-wrap mb-3">
                {uniqueTags.map((tag) => (
                  <span
                    key={tag}
                    className="px-2 py-0.5 bg-gray-800 text-gray-300 text-xs rounded-full"
                  >
                    {tag}
                  </span>
                ))}
              </div>
            )}
            <p className="text-sm text-gray-400 mb-3">
              Showing different songs with a similar feel and energy
            </p>
            <Link href="/" className="text-sm text-blue-400 hover:text-blue-300">
              &larr; Back to search
            </Link>
          </div>
        );
      })()}

      {/* AI Answer — shows skeleton while loading, answer when ready, nothing if null */}
      <AIAnswer
        data={
          data
            ? {
                answer: data.answer || "",
                citations: data.citations,
              }
            : null
        }
        isLoading={isLoading}
        hasError={data?.answer === null}
      />

      {/* Error */}
      {error && (
        <div className="bg-red-900/20 border border-red-800 rounded-lg p-4 text-red-300">
          {error}
        </div>
      )}

      {/* Results */}
      {isLoading ? (
        <div className="space-y-4">
          {[1, 2, 3].map((i) => (
            <div
              key={i}
              className="bg-gray-900 border border-gray-800 rounded-lg p-4 animate-pulse"
            >
              <div className="h-4 bg-gray-800 rounded w-1/2 mb-2"></div>
              <div className="h-3 bg-gray-800 rounded w-1/3 mb-3"></div>
              <div className="h-3 bg-gray-800 rounded w-3/4"></div>
            </div>
          ))}
        </div>
      ) : data && data.results.length > 0 ? (
        <div className="space-y-3">
          <p className="text-sm text-gray-500">{data.results.length} results</p>
          {data.results.map((result, i) => (
            <ResultCard key={result.id} result={result} index={i + 1} />
          ))}
        </div>
      ) : (
        data && (
          <div className="text-center py-12">
            <p className="text-gray-400 text-lg mb-2">
              No results found for &ldquo;{query}&rdquo;
            </p>
            <p className="text-gray-500 text-sm">
              Try broadening your search or check spelling of song names.
            </p>
          </div>
        )
      )}
    </div>
  );
}

function HeaderSearchBar() {
  const searchParams = useSearchParams();
  const query = searchParams.get("q") || "";
  return <SearchBar initialQuery={query} size="small" />;
}

export default function SearchPage() {
  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b border-gray-800 px-4 py-3">
        <div className="max-w-4xl mx-auto flex items-center gap-4">
          <Link href="/" className="text-xl font-bold text-blue-400 shrink-0">
            Phish Jams AI
          </Link>
          <Suspense fallback={<div className="flex-1" />}>
            <HeaderSearchBar />
          </Suspense>
        </div>
      </header>

      <main className="flex-1 max-w-4xl mx-auto w-full px-4 py-6">
        <Suspense
          fallback={
            <div className="text-center py-20 text-gray-500">Loading...</div>
          }
        >
          <SearchContent />
        </Suspense>
      </main>
    </div>
  );
}
