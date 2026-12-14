// Custom themed dropdown (v1.0.3): replaces every native <select>.
// Native select popups ignored the app theme — light-grey list with
// pale cream text in night theme, nearly unreadable. This component
// renders the open list in-theme with WCAG AA contrast in both the
// night hall and parchment themes, fa RTL + en LTR, with full
// keyboard support (arrows / Enter / Escape / Home / End).
import { useEffect, useId, useRef, useState } from 'react';
import { Icon } from './icons';

export interface DropdownOption {
  value: string;
  label: string;
  /** Suggestion-engine recommendation: highlighted in the list. */
  recommended?: boolean;
}

export function Dropdown({ value, options, onChange, placeholder, ariaLabel, className }: {
  value: string;
  options: DropdownOption[];
  onChange: (value: string) => void;
  placeholder?: string;
  ariaLabel?: string;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [up, setUp] = useState(false);
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const listId = useId();
  const selected = options.find((o) => o.value === value);

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', onDoc);
    return () => document.removeEventListener('mousedown', onDoc);
  }, [open ]);

  useEffect(() => {
    if (open) {
      const idx = Math.max(0, options.findIndex((o) => o.value === value));
      setActive(idx);
      // Flip upward when the list would run off the viewport bottom
      // (classification form sits low in the inbox/document page).
      const rect = rootRef.current?.getBoundingClientRect();
      if (rect) {
        const below = window.innerHeight - rect.bottom;
        setUp(below < 300 && rect.top > below);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  useEffect(() => {
    listRef.current?.querySelector(`[data-idx="${active}"]`)
      ?.scrollIntoView({ block: 'nearest' });
  }, [active, open]);

  const choose = (v: string) => { onChange(v); setOpen(false); };

  const onKey = (e: React.KeyboardEvent) => {
    if (!open) {
      if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(e.key)) {
        e.preventDefault(); setOpen(true);
      }
      return;
    }
    if (e.key === 'Escape') { e.preventDefault(); setOpen(false); }
    else if (e.key === 'ArrowDown') {
      e.preventDefault(); setActive((a) => Math.min(options.length - 1, a + 1));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault(); setActive((a) => Math.max(0, a - 1));
    } else if (e.key === 'Home') { e.preventDefault(); setActive(0); }
    else if (e.key === 'End') { e.preventDefault(); setActive(options.length - 1); }
    else if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      if (options[active]) choose(options[active].value);
    } else if (e.key === 'Tab') setOpen(false);
  };

  return (
    <div className={`dd ${className ?? ''}`} ref={rootRef}>
      <button type="button" className="dd-btn" aria-haspopup="listbox"
        aria-expanded={open} aria-controls={listId} aria-label={ariaLabel}
        onClick={() => setOpen((o) => !o)} onKeyDown={onKey}>
        <span className={`dd-value ${selected ? '' : 'dd-placeholder'}`}>
          {selected ? `${selected.recommended ? '✨ ' : ''}${selected.label}` : (placeholder ?? '')}
        </span>
        <span className={`dd-chev ${open ? 'open' : ''}`} aria-hidden="true">▾</span>
      </button>
      {open && (
        <div className={`dd-list ${up ? 'dd-up' : ''}`} role="listbox" id={listId} ref={listRef}
          aria-label={ariaLabel}>
          {options.map((o, i) => (
            <div key={`${o.value}:${i}`} data-idx={i} role="option"
              aria-selected={o.value === value}
              className={`dd-opt ${o.value === value ? 'selected' : ''} ${i === active ? 'active' : ''} ${o.recommended ? 'recommended' : ''}`}
              onMouseEnter={() => setActive(i)}
              onMouseDown={(e) => { e.preventDefault(); choose(o.value); }}>
              <span className="dd-opt-label">{o.recommended ? '✨ ' : ''}{o.label}</span>
              {o.value === value && <Icon name="check" size={15} />}
            </div>
          ))}
          {options.length === 0 && <div className="dd-opt dd-empty">—</div>}
        </div>
      )}
    </div>
  );
}
