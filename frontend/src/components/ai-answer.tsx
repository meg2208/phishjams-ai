"use client";

import DOMPurify from "dompurify";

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

  // If LLM failed, don't show the answer section at all — results are still below
  if (hasError || !data || !data.answer) return null;

  // Replace citation markers [1], [2] etc with clickable links that scroll to results
  const formattedAnswer = data.answer.replace(
    /\[(\d+)\]/g,
    (_match, num) => {
      const citation = data.citations.find((c) => c.index === parseInt(num));
      if (!citation) return `[${num}]`;
      return `<a href="#result-${num}" class="inline-flex items-center justify-center w-5 h-5 text-xs bg-blue-600/30 text-blue-300 rounded-full hover:bg-blue-600/50 transition-colors no-underline">${num}</a>`;
    }
  );

  return (
    <div className="bg-gradient-to-br from-gray-900/80 to-gray-900/40 border border-gray-700 rounded-xl p-6">
      <div className="flex items-center gap-2 mb-3">
        <div className="w-2 h-2 bg-blue-500 rounded-full"></div>
        <span className="text-sm font-medium text-gray-400">AI Answer</span>
      </div>
      <div
        className="text-gray-200 leading-relaxed prose prose-invert prose-sm max-w-none
          [&_strong]:text-gray-100 [&_p]:mb-3 [&_a]:no-underline"
        dangerouslySetInnerHTML={{
          __html: DOMPurify.sanitize(formatMarkdown(formattedAnswer), {
            ALLOWED_TAGS: ["p", "strong", "br", "a"],
            ALLOWED_ATTR: ["href", "class"],
          }),
        }}
      />
    </div>
  );
}

function formatMarkdown(text: string): string {
  const html = text
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\n\n/g, "</p><p>")
    .replace(/\n/g, "<br/>");
  return `<p>${html}</p>`;
}
