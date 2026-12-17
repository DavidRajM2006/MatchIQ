import { useEffect, useId, useState } from 'react'
import { useFootballPlayerSearch } from '../../api/footballHooks'
import type { FootballPlayerSearchResult } from '../../api/types'

interface Props {
  label: string
  onSelect: (player: FootballPlayerSearchResult) => void
  placeholder?: string
  className?: string
}

/** Debounced search by known name ("Messi") or full name, keyboard-friendly. */
export function FootballPlayerSearch({ label, onSelect, placeholder = 'Search players…', className }: Props) {
  const [text, setText] = useState('')
  const [term, setTerm] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const listId = useId()

  useEffect(() => {
    const t = setTimeout(() => setTerm(text), 250)
    return () => clearTimeout(t)
  }, [text])

  const results = useFootballPlayerSearch(term)
  const items = term.trim().length >= 2 ? (results.data ?? []) : []

  function choose(p: FootballPlayerSearchResult) {
    onSelect(p)
    setText('')
    setTerm('')
    setOpen(false)
  }

  return (
    <div className={`relative ${className ?? ''}`}>
      <label className="sr-only" htmlFor={`${listId}-input`}>
        {label}
      </label>
      <input
        id={`${listId}-input`}
        type="search"
        role="combobox"
        aria-expanded={open && items.length > 0}
        aria-controls={listId}
        aria-autocomplete="list"
        autoComplete="off"
        placeholder={placeholder}
        value={text}
        maxLength={60}
        onChange={(e) => {
          setText(e.target.value)
          setOpen(true)
          setActive(0)
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') setActive((a) => Math.min(a + 1, items.length - 1))
          else if (e.key === 'ArrowUp') setActive((a) => Math.max(a - 1, 0))
          else if (e.key === 'Enter' && items[active]) {
            e.preventDefault()
            choose(items[active])
          } else if (e.key === 'Escape') setOpen(false)
        }}
        className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
      />
      {open && items.length > 0 && (
        <ul
          id={listId}
          role="listbox"
          className="absolute z-20 mt-1 max-h-72 w-full overflow-auto rounded-md border border-slate-200 bg-white py-1 text-sm shadow-lg"
        >
          {items.map((p, i) => (
            <li
              key={p.id}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => {
                e.preventDefault()
                choose(p)
              }}
              onMouseEnter={() => setActive(i)}
              className={`flex cursor-pointer justify-between gap-3 px-3 py-1.5 ${i === active ? 'bg-emerald-50' : ''}`}
            >
              <span className="min-w-0">
                <span className="block truncate">{p.name}</span>
                <span className="block truncate text-xs text-slate-500">
                  {[p.team, p.full_name && p.full_name !== p.name ? p.full_name : null].filter(Boolean).join(' · ')}
                </span>
              </span>
              <span className="shrink-0 text-xs text-slate-500">{p.appearances} apps</span>
            </li>
          ))}
        </ul>
      )}
      {open && term.trim().length >= 2 && results.isSuccess && items.length === 0 && (
        <p className="absolute z-20 mt-1 w-full rounded-md border border-slate-200 bg-white px-3 py-2 text-sm text-slate-500 shadow-lg">
          No players found.
        </p>
      )}
    </div>
  )
}
