import SearchBar from "@/components/search-bar";
import HomepageModelSelector from "@/components/homepage-model-selector";

const EXAMPLE_QUERIES = [
  "best Ghost 1997",
  "dark ambient jams",
  "DWD > Gin",
  "What happened at Big Cypress?",
  "best show for a first-timer",
  "cowfunk groove jams",
  "Tahoe Tweezer",
  "12/31/95 setlist",
];

export default function HomePage() {
  return (
    <main className="flex-1 flex flex-col items-center justify-center px-4">
      <div className="text-center mb-8">
        <h1 className="text-5xl font-bold tracking-tight mb-3 bg-gradient-to-r from-blue-400 to-purple-400 bg-clip-text text-transparent">
          Phish Jams AI
        </h1>
        <p className="text-lg text-gray-400">
          The smartest Phish companion. Search 46,000+ performances.
        </p>
      </div>

      <SearchBar size="large" />

      <div className="mt-8 flex flex-wrap justify-center gap-2 max-w-2xl">
        {EXAMPLE_QUERIES.map((q) => (
          <a
            key={q}
            href={`/search?q=${encodeURIComponent(q)}`}
            className="px-3 py-1.5 bg-gray-900 border border-gray-800 rounded-full text-sm text-gray-400 hover:text-gray-200 hover:border-gray-600 transition-colors"
          >
            {q}
          </a>
        ))}
      </div>

      <div className="mt-8">
        <HomepageModelSelector />
      </div>
    </main>
  );
}
