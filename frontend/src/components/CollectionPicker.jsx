import React, { useState, useRef, useEffect, useCallback } from 'react';
import { createPortal } from 'react-dom';
import { getCollectionTagStyle } from '../utils';

function getDotColor(collectionName) {
  const key = (collectionName || 'general').toLowerCase();
  if (key === 'general') return 'bg-zinc-400';
  if (key === 'startup') return 'bg-orange-500';
  if (key === 'coding') return 'bg-emerald-500';
  if (key === 'recipes') return 'bg-rose-500';
  if (key === 'fitness') return 'bg-purple-500';
  const dots = ['bg-orange-500', 'bg-emerald-500', 'bg-rose-500', 'bg-purple-500'];
  let hash = 0;
  for (let i = 0; i < key.length; i++) {
    hash = (hash << 5) - hash + key.charCodeAt(i);
    hash |= 0;
  }
  return dots[Math.abs(hash) % dots.length];
}

export default function CollectionPicker({
  value = 'General',
  collections = [],
  onChange,
  compact = false,
  align = 'left',
}) {
  const [open, setOpen] = useState(false);
  const [coords, setCoords] = useState({ top: 0, left: 0, flipUp: false });
  const buttonRef = useRef(null);
  const menuRef = useRef(null);

  const updatePosition = useCallback(() => {
    if (!buttonRef.current) return;
    const rect = buttonRef.current.getBoundingClientRect();
    const menuWidth = 192; // w-48
    const estimatedHeight = 220;
    const spaceBelow = window.innerHeight - rect.bottom;
    const flipUp = spaceBelow < estimatedHeight && rect.top > estimatedHeight;

    let left = align === 'right' ? rect.right - menuWidth : rect.left;
    left = Math.max(8, Math.min(left, window.innerWidth - menuWidth - 8));

    setCoords({
      top: flipUp ? rect.top - 6 : rect.bottom + 6,
      left,
      flipUp,
    });
  }, [align]);

  useEffect(() => {
    if (!open) return;
    updatePosition();

    const handleOutside = (e) => {
      if (
        buttonRef.current?.contains(e.target) ||
        menuRef.current?.contains(e.target)
      ) {
        return;
      }
      setOpen(false);
    };
    const handleEsc = (e) => {
      if (e.key === 'Escape') setOpen(false);
    };
    const handleScrollOrResize = () => setOpen(false);

    document.addEventListener('mousedown', handleOutside);
    window.addEventListener('keydown', handleEsc);
    window.addEventListener('scroll', handleScrollOrResize, true);
    window.addEventListener('resize', handleScrollOrResize);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      window.removeEventListener('keydown', handleEsc);
      window.removeEventListener('scroll', handleScrollOrResize, true);
      window.removeEventListener('resize', handleScrollOrResize);
    };
  }, [open, updatePosition]);

  const options = ['General', ...collections.filter((c) => c.toLowerCase() !== 'general')];
  const tagStyle = getCollectionTagStyle(value);

  return (
    <div className="relative inline-block" onClick={(e) => e.stopPropagation()}>
      <button
        ref={buttonRef}
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          setOpen((prev) => !prev);
        }}
        title="Move to collection"
        className={`inline-flex items-center gap-1.5 font-medium rounded-lg border transition-all cursor-pointer select-none hover:brightness-95 active:scale-95 ${
          compact ? 'text-[11px] px-2 py-0.5' : 'text-[11px] px-2.5 py-1'
        } ${tagStyle}`}
      >
        <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${getDotColor(value)}`} />
        <span className="truncate max-w-[110px]">{value}</span>
        <svg
          className={`w-3 h-3 opacity-60 transition-transform duration-150 ${open ? 'rotate-180' : ''}`}
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="m6 9 6 6 6-6" />
        </svg>
      </button>

      {open &&
        createPortal(
          <div
            ref={menuRef}
            onClick={(e) => e.stopPropagation()}
            style={{
              position: 'fixed',
              top: `${coords.top}px`,
              left: `${coords.left}px`,
              transform: coords.flipUp ? 'translateY(-100%)' : 'none',
            }}
            className="w-48 bg-white border border-[#EAEAEA] rounded-2xl p-1.5 shadow-xl shadow-zinc-900/15 z-[100] animate-fade"
          >
            <div className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
              Move to collection
            </div>
            <div className="flex flex-col gap-0.5 max-h-52 overflow-y-auto">
              {options.map((col) => {
                const isSelected = col.toLowerCase() === (value || 'General').toLowerCase();
                return (
                  <button
                    key={col}
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      setOpen(false);
                      if (!isSelected && onChange) {
                        onChange(col);
                      }
                    }}
                    className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-xl text-xs transition-colors cursor-pointer ${
                      isSelected
                        ? 'bg-zinc-900 text-white font-medium'
                        : 'text-zinc-700 hover:bg-zinc-100'
                    }`}
                  >
                    <span className="flex items-center gap-2 truncate">
                      <span
                        className={`w-2 h-2 rounded-full shrink-0 ${
                          isSelected ? 'bg-white' : getDotColor(col)
                        }`}
                      />
                      <span className="truncate">{col}</span>
                    </span>
                    {isSelected ? (
                      <svg className="w-3.5 h-3.5 shrink-0" fill="none" stroke="currentColor" strokeWidth="2.5" viewBox="0 0 24 24">
                        <polyline points="20 6 9 17 4 12" />
                      </svg>
                    ) : null}
                  </button>
                );
              })}
            </div>
          </div>,
          document.body
        )}
    </div>
  );
}
