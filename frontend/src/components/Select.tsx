import { useEffect, useRef, useState } from 'react';
import { useT } from '../lib/i18n';
import { Icon } from './Icon';

export interface SelectOption {
  value: number | string;
  label: string;
}

interface SelectProps {
  value: number | string | null;
  onChange: (value: any) => void;
  options: SelectOption[];
  label?: string;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
  /** Whether to show a search box inside the dropdown. */
  searchable?: boolean;
}

const TRIGGER =
  'flex min-h-9 w-full cursor-pointer items-center justify-between gap-2 rounded-xl border bg-surface px-2.5 py-1 text-left text-sm text-ink transition-colors disabled:cursor-not-allowed disabled:opacity-55';

const OPTION =
  'flex w-full min-w-0 cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-1 text-left text-sm text-ink transition-colors hover:bg-surface-low';

export function Select({
  value,
  onChange,
  options,
  label,
  placeholder,
  disabled = false,
  className = '',
  searchable = true,
}: SelectProps) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const containerRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

  const selectedOption = options.find((opt) => opt.value === value) ?? null;

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    if (open) {
      document.addEventListener('mousedown', handleClickOutside);
      if (searchable) {
        // Small delay to ensure the input is rendered
        setTimeout(() => searchInputRef.current?.focus(), 50);
      }
    }
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [open, searchable]);

  const filteredOptions = searchable
    ? options.filter((opt) => opt.label.toLowerCase().includes(search.toLowerCase()))
    : options;

  function handleSelect(optionValue: number | string) {
    onChange(optionValue);
    setOpen(false);
    setSearch('');
  }

  return (
    <div className={`relative ${className}`} ref={containerRef}>
      <button
        type="button"
        className={`${TRIGGER} ${open ? 'border-accent' : 'border-line hover:border-ink-soft/40'}`}
        disabled={disabled}
        onClick={() => setOpen(!open)}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={label}
        role="combobox"
        data-testid="select-trigger"
      >
        <div className="flex min-w-0 flex-col items-start">
          {label && (
            <span className="text-2xs leading-4 font-semibold tracking-wide text-ink-soft uppercase">
              {label}
            </span>
          )}
          <span className={`w-full truncate ${selectedOption ? '' : 'text-ink-soft'}`}>
            {selectedOption ? selectedOption.label : (placeholder ?? t('common.selectPlaceholder'))}
          </span>
        </div>
        <Icon
          name="expand_more"
          size={18}
          className={`shrink-0 text-ink-soft transition-transform ${open ? 'rotate-180' : ''}`}
        />
      </button>

      {open && (
        <div className="scroll-slim animate-dropdown absolute inset-x-0 z-40 mt-1 max-h-56 overflow-y-auto rounded-xl border border-line bg-surface p-1 shadow-lg">
          {searchable && (
            <div className="mb-1 flex items-center gap-2 rounded-lg bg-surface-low px-2 py-1 text-ink-soft">
              <Icon name="search" size={16} />
              <input
                ref={searchInputRef}
                type="text"
                className="w-full border-0 bg-transparent text-sm text-ink outline-none"
                value={search}
                placeholder={t('common.searchOptions')}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
          )}
          <ul className="flex flex-col gap-0.5" role="listbox">
            {filteredOptions.length === 0 ? (
              <li className="px-2.5 py-1.5 text-sm text-ink-soft">{t('common.noResults')}</li>
            ) : (
              filteredOptions.map((opt) => (
                <li key={opt.value} role="option" aria-selected={opt.value === value}>
                  <button
                    type="button"
                    className={`${OPTION} ${opt.value === value ? 'bg-surface-low font-semibold' : ''}`}
                    onClick={() => handleSelect(opt.value)}
                  >
                    <span className="truncate">{opt.label}</span>
                    {opt.value === value && (
                      <Icon name="check" size={16} className="shrink-0 text-accent" />
                    )}
                  </button>
                </li>
              ))
            )}
          </ul>
        </div>
      )}
    </div>
  );
}
