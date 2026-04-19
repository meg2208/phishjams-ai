"use client";

import ReactMarkdown from "react-markdown";

interface AIAnswerData {
  answer: string;
  citations: { index: number; show_date?: string | null }[];
}

export default function AIAnswer({
  data,
  isLoading,
  hasError = false,
}: {
  data: AIAnswerData | null;
  isLoading: boolean;
  hasError?: boolean;
}) {
  if (isLoading) {
    return (
      <div className="bg-gray-900/50 border border-gray-800 rounded-xl p-6 animate-pulse">
        <div className="h-4 bg-gray-800 rounded w-3/4 mb-3"></div>
        <div className="h-4 bg-gray-800 rounded w-full mb-3"></div>
        <div className="h-4 bg-gray-800 rounded w-5/6 mb-3"></div>
        <div className="h-4 bg-gray-800 rounded w-2/3"></div>
      </div>
    );
  }

  if (hasError || !data || !data.answer) return null;

  // Rewrite citation markers [1] → [1](#result-1) so react-markdown
  // renders them as links via the standard markdown pipeline.
  const citationIndices = new Set(data.citations.map((c) => c.index));
  const answerWithCitationLinks = data.answer.replace(
    /\[(\d+)\]/g,
    (match, num) =>
      citationIndices.has(parseInt(num)) ? `[${num}](#result-${num})` : match,
  );

  return (
    <div className="bg-gradient-to-br from-gray-900/80 to-gray-900/40 border border-gray-700 rounded-xl p-6">
      <div className="flex items-center gap-2 mb-3">
        <div className="w-2 h-2 bg-blue-500 rounded-full"></div>
        <span className="text-sm font-medium text-gray-400">AI Answer</span>
      </div>
      <div className="text-gray-200 leading-relaxed">
        <ReactMarkdown
          components={{
            h1: ({ children }) => (
              <h3 className="text-lg font-semibold text-gray-100 mt-4 mb-2 first:mt-0">
                {children}
              </h3>
            ),
            h2: ({ children }) => (
              <h4 className="text-base font-semibold text-gray-100 mt-4 mb-2 first:mt-0">
                {children}
              </h4>
            ),
            h3: ({ children }) => (
              <h5 className="text-sm font-semibold text-gray-100 mt-3 mb-2 first:mt-0">
                {children}
              </h5>
            ),
            p: ({ children }) => <p className="mb-3 last:mb-0">{children}</p>,
            ul: ({ children }) => (
              <ul className="list-disc list-outside ml-5 mb-3 space-y-1">{children}</ul>
            ),
            ol: ({ children }) => (
              <ol className="list-decimal list-outside ml-5 mb-3 space-y-1">{children}</ol>
            ),
            li: ({ children }) => <li className="leading-relaxed">{children}</li>,
            strong: ({ children }) => (
              <strong className="font-semibold text-gray-100">{children}</strong>
            ),
            em: ({ children }) => <em className="italic">{children}</em>,
            code: ({ children }) => (
              <code className="px-1 py-0.5 rounded bg-gray-800 text-gray-200 text-xs font-mono">
                {children}
              </code>
            ),
            a: ({ href, children }) => {
              // Citation links render as pill badges; external links stay as anchors.
              if (href?.startsWith("#result-")) {
                return (
                  <a
                    href={href}
                    className="inline-flex items-center justify-center w-5 h-5 text-xs bg-blue-600/30 text-blue-300 rounded-full hover:bg-blue-600/50 transition-colors no-underline align-baseline"
                  >
                    {children}
                  </a>
                );
              }
              return (
                <a href={href} className="text-blue-400 hover:text-blue-300 underline">
                  {children}
                </a>
              );
            },
            blockquote: ({ children }) => (
              <blockquote className="border-l-2 border-gray-600 pl-3 italic text-gray-300 my-3">
                {children}
              </blockquote>
            ),
          }}
        >
          {answerWithCitationLinks}
        </ReactMarkdown>
      </div>
    </div>
  );
}
