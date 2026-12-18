# Contributing

Bug reports and pull requests are welcome. For a larger change, please open an issue first.

1. Set the project up as described in the [README](README.md#getting-started).
2. Create a branch, make the change and add a test for it.
3. Run the checks below (CI runs the same ones).
4. Open a pull request that says what changed and why.

```bash
# in backend/
ruff check . && ruff format --check . && mypy app tests && pytest -q

# in frontend/
npm run lint && npm run typecheck && npm test && npm run build
```

After changing the API, regenerate the website's types with `npm run gen:api` while the backend runs.

## Ground rules
- **No data in commits.** StatsBomb and Highlightly data may not be redistributed. Test matches are invented.
- **No secrets in commits.** Keys belong in `backend/.env`, which git ignores.
- **No invented statistics.** Every figure comes from a named source, and gaps are shown as gaps.
- **Cricket and football stay separate.** Neither module imports the other; tests check this.
