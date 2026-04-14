import Link from "next/link";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface Song {
  song_name: string;
  position: number;
  duration: number | null;
  duration_formatted: string | null;
  transition_in: string | null;
  transition_out: string | null;
  is_jamchart: boolean;
  jamchart_description: string | null;
  gap: number | null;
  is_debut: boolean;
  tags: string[];
  phishin_track_url: string | null;
  footnote: string | null;
}

interface SetData {
  set_number: number;
  set_label: string;
  songs: Song[];
}

interface RecordingData {
  source_type: string | null;
  phishin_url: string | null;
  duration_seconds: number | null;
}

interface ShowData {
  show_date: string;
  venue: string | null;
  city: string | null;
  state: string | null;
  country: string | null;
  tour: string | null;
  era: string;
  rating: number | null;
  num_ratings: number;
  show_notes: string | null;
  setlist: SetData[];
  recordings: RecordingData[];
}

async function fetchShow(date: string): Promise<ShowData | null> {
  try {
    const res = await fetch(`${API_URL}/api/shows/${date}`, {
      cache: "no-store",
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

function TransitionArrow({ transition }: { transition: string | null }) {
  if (!transition) return null;
  const display = transition === ">" ? " > " : transition === "->" ? " -> " : ", ";
  return (
    <span className="text-gray-500 font-mono text-sm">{display}</span>
  );
}

export default async function ShowPage({
  params,
}: {
  params: Promise<{ date: string }>;
}) {
  const { date } = await params;
  const show = await fetchShow(date);

  if (!show) {
    return (
      <div className="min-h-screen bg-gray-950 text-gray-100 flex items-center justify-center">
        <div className="text-center">
          <h1 className="text-4xl font-bold mb-4">Show Not Found</h1>
          <p className="text-gray-400 mb-6">
            No show found for {date}
          </p>
          <Link href="/" className="text-blue-400 hover:text-blue-300">
            Back to search
          </Link>
        </div>
      </div>
    );
  }

  const location = [show.venue, show.city, show.state]
    .filter(Boolean)
    .join(", ");

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100">
      {/* Header */}
      <header className="border-b border-gray-800 px-4 py-3">
        <div className="max-w-4xl mx-auto flex items-center gap-4">
          <Link href="/" className="text-xl font-bold text-blue-400">
            Phish Jams AI
          </Link>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-4 py-8">
        {/* Show header */}
        <div className="mb-8">
          <h1 className="text-3xl font-bold mb-2">{show.show_date}</h1>
          <p className="text-xl text-gray-300">{location}</p>
          <div className="flex items-center gap-4 mt-3 text-sm text-gray-400">
            {show.tour && <span>{show.tour}</span>}
            <span>Era: {show.era}</span>
            {show.rating && (
              <span>
                Rating: {show.rating.toFixed(1)} ({show.num_ratings})
              </span>
            )}
          </div>
          {show.recordings.length > 0 && (
            <div className="mt-3">
              {show.recordings.map((rec, i) => (
                <a
                  key={i}
                  href={rec.phishin_url || "#"}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-900/30 text-blue-300 rounded-lg text-sm hover:bg-blue-900/50 transition-colors"
                >
                  Listen on Phish.in
                  {rec.source_type && (
                    <span className="text-blue-400/60">
                      ({rec.source_type})
                    </span>
                  )}
                </a>
              ))}
            </div>
          )}
        </div>

        {/* Setlist */}
        <div className="space-y-6">
          {show.setlist.map((set) => (
            <div key={set.set_number}>
              <h2 className="text-lg font-semibold text-gray-300 mb-3 border-b border-gray-800 pb-1">
                {set.set_label}
              </h2>
              <div className="space-y-1">
                {set.songs.map((song, i) => (
                  <div
                    key={i}
                    className={`flex items-start gap-3 py-1.5 px-2 rounded ${
                      song.is_jamchart
                        ? "bg-amber-900/10 border-l-2 border-amber-500"
                        : ""
                    }`}
                  >
                    <div className="flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span
                          className={`font-medium ${
                            song.is_jamchart
                              ? "text-amber-200"
                              : "text-gray-200"
                          }`}
                        >
                          {song.song_name}
                        </span>
                        {song.duration_formatted && (
                          <span className="text-gray-500 text-sm font-mono">
                            [{song.duration_formatted}]
                          </span>
                        )}
                        {song.is_jamchart && (
                          <span className="px-1.5 py-0.5 bg-amber-900/40 text-amber-300 text-xs rounded">
                            Jam Chart
                          </span>
                        )}
                        {song.is_debut && (
                          <span className="px-1.5 py-0.5 bg-green-900/40 text-green-300 text-xs rounded">
                            Debut
                          </span>
                        )}
                        {song.gap !== null && song.gap > 50 && (
                          <span className="px-1.5 py-0.5 bg-purple-900/40 text-purple-300 text-xs rounded">
                            {song.gap} show gap
                          </span>
                        )}
                        {song.transition_out && (
                          <TransitionArrow transition={song.transition_out} />
                        )}
                      </div>
                      {song.tags.length > 0 && (
                        <div className="flex gap-1 mt-1">
                          {song.tags.map((tag) => (
                            <span
                              key={tag}
                              className="px-1.5 py-0.5 bg-gray-800 text-gray-400 text-xs rounded"
                            >
                              {tag}
                            </span>
                          ))}
                        </div>
                      )}
                      {song.jamchart_description && (
                        <p className="text-sm text-amber-200/70 mt-1 italic">
                          {song.jamchart_description}
                        </p>
                      )}
                      {song.footnote && (
                        <p className="text-sm text-gray-500 mt-1">
                          {song.footnote}
                        </p>
                      )}
                    </div>
                    {song.phishin_track_url && (
                      <a
                        href={song.phishin_track_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs text-blue-400 hover:text-blue-300 shrink-0 mt-1"
                      >
                        Listen
                      </a>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>

        {/* Show Notes */}
        {show.show_notes && (
          <div className="mt-8 p-4 bg-gray-900 border border-gray-800 rounded-lg">
            <h2 className="text-lg font-semibold text-gray-300 mb-2">
              Show Notes
            </h2>
            <p className="text-gray-400 text-sm leading-relaxed">
              {show.show_notes}
            </p>
          </div>
        )}
      </main>
    </div>
  );
}
