import React, { useState } from 'react';
import SaveToast from './SaveToast';

export default function AddReelForm({ onSave, pendingCount = 0, toast }) {
  const [url, setUrl] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    const trimmed = url.trim();
    if (!trimmed) return;
    // Clear input immediately so the UI feels instant and never frozen
    setUrl('');
    onSave(trimmed);
  };

  return (
    <section className="max-w-2xl mx-auto w-full text-center">
      <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white border border-zinc-200/80 shadow-xs text-[11px] font-medium text-zinc-600 mb-4">
        <span className="w-1.5 h-1.5 rounded-full ig-gradient" />
        <span>AI-Powered Visual &amp; Speech Archive</span>
      </div>
      <h1 className="text-3xl sm:text-4xl font-bold tracking-tight text-zinc-900 mb-2.5">
        Save any reel, <span className="ig-gradient-text">search anytime</span>
      </h1>
      <p className="text-sm text-zinc-500 mb-6 max-w-md mx-auto">
        Archive Instagram reels with instant summaries, speech transcripts, and local visual search.
      </p>

      <form
        className="group flex flex-col sm:flex-row items-stretch sm:items-center gap-2 p-2 bg-white/95 backdrop-blur-sm border border-zinc-200/90 rounded-2xl shadow-[0_8px_30px_rgba(24,24,27,0.05)] hover:border-zinc-300 focus-within:border-rose-300 focus-within:ring-4 focus-within:ring-rose-500/10 transition-all"
        id="addReelForm"
        onSubmit={handleSubmit}
      >
        <div className="relative flex-1 flex items-center gap-2.5 pl-1.5">
          <div className="w-8 h-8 rounded-xl bg-zinc-50 border border-zinc-200/70 flex items-center justify-center text-zinc-400 group-focus-within:text-rose-500 group-focus-within:bg-rose-50/60 group-focus-within:border-rose-200/70 transition-colors shrink-0">
            <svg
              className="w-4 h-4"
              fill="none"
              stroke="currentColor"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="2"
              viewBox="0 0 24 24"
            >
              <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"></path>
              <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"></path>
            </svg>
          </div>
          <input
            className="w-full py-2 pr-2 text-sm bg-transparent border-0 focus:outline-none placeholder:text-zinc-400 text-zinc-800"
            id="reelUrlInput"
            placeholder="Paste Instagram reel link…"
            required
            type="url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
          {url ? (
            <button
              type="button"
              onClick={() => setUrl('')}
              aria-label="Clear link"
              className="p-1.5 text-zinc-400 hover:text-zinc-600 rounded-lg hover:bg-zinc-100 transition-colors cursor-pointer shrink-0"
            >
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                <path d="M18 6 6 18M6 6l12 12" />
              </svg>
            </button>
          ) : null}
        </div>
        <button
          className="ig-gradient hover:opacity-95 text-white font-semibold text-sm px-5 py-2.5 rounded-xl transition-all duration-150 shadow-md shadow-rose-500/20 hover:shadow-lg hover:shadow-rose-500/30 shrink-0 flex items-center justify-center gap-2 cursor-pointer active:scale-95"
          id="saveReelBtn"
          type="submit"
        >
          <span>Save reel</span>
          <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2.2" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" d="M5 12h14m-6-6 6 6-6 6" />
          </svg>
        </button>
      </form>

      {pendingCount > 0 ? (
        <div className="mt-3 inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-amber-50/90 text-amber-700 border border-amber-200/80 text-xs font-medium animate-fade">
          <svg className="w-3.5 h-3.5 animate-spin text-amber-500 shrink-0" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
          </svg>
          <span>
            Fetching {pendingCount > 1 ? `${pendingCount} reels` : 'reel'} &amp; thumbnail in background…
          </span>
        </div>
      ) : null}

      <SaveToast toast={toast} />
    </section>
  );
}
