// Cricket and football are separate features: neither may import the other, and shared
// code (components, lib) must not import a sport. Mirrors backend/tests/test_architecture.py.
// Sources are read through Vite's import.meta.glob, so no Node APIs are needed.
const sources = import.meta.glob<string>(['./**/*.ts', './**/*.tsx', '!./**/*.test.*'], {
  query: '?raw',
  import: 'default',
  eager: true,
})

/** Resolve "../../api/types" seen in "./features/cricket/x.tsx" to "api/types". */
function resolveImport(file: string, spec: string): string {
  const parts = file.split('/').slice(1, -1)
  for (const seg of spec.split('/')) {
    if (seg === '..') parts.pop()
    else if (seg !== '.') parts.push(seg)
  }
  return parts.join('/')
}

function violations(folder: string, forbidden: RegExp): string[] {
  return Object.entries(sources)
    .filter(([file]) => file.startsWith(`./${folder}/`))
    .flatMap(([file, text]) =>
      [...text.matchAll(/from '(\.[^']*)'|import\('(\.[^']*)'\)/g)]
        .map((m) => resolveImport(file, m[1] ?? m[2]))
        .filter((target) => forbidden.test(target))
        .map((target) => `${file} -> ${target}`),
    )
}

describe('architecture', () => {
  it('finds the source files', () => {
    expect(Object.keys(sources).some((f) => f.startsWith('./features/cricket/'))).toBe(true)
    expect(Object.keys(sources).some((f) => f.startsWith('./features/football/'))).toBe(true)
  })

  it('keeps cricket free of football', () => {
    expect(violations('features/cricket', /football/i)).toEqual([])
  })

  it('keeps football free of cricket', () => {
    expect(violations('features/football', /cricket/i)).toEqual([])
  })

  it('keeps shared code free of either sport', () => {
    for (const folder of ['components', 'lib', 'pages']) {
      expect(violations(folder, /^features\/|cricketHooks|footballHooks/)).toEqual([])
    }
  })
})
