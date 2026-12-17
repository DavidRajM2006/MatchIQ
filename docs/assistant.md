# AI assistant ("Ask MatchIQ")

Visitors ask questions in plain words ("Compare Rohit Sharma and Virat Kohli in T20Is").
Claude (Anthropic's model, `claude-opus-5-5` by default) answers by calling MatchIQ's own
statistics through a fixed set of read-only **tools**, then writes the answer.

## How it works
```
browser ──POST /api/v1/assistant/chat──▶ FastAPI ──▶ Claude API
   ▲            (server-sent events)       │  ▲            │ "call search_cricket_players"
   │                                       ▼  │            ▼
   └── status lines, streamed answer ◀── tools (cricket_tools.py / football_tools.py)
                                           └─ the same analytics code as the REST API
```
1. The conversation (earlier questions and answers as plain text, plus the new question)
   is sent to Claude with the system prompt and 21 tool definitions.
2. Claude asks for tools; the backend validates each input against its Pydantic model and
   runs it. Results go back to Claude; this repeats (at most 8 steps per question).
3. The answer streams to the page, followed by the data sources the tools used.

Code: `backend/app/assistant/` (`engine.py` the loop and system prompt, `*_tools.py` the
tools, `router.py` the endpoint), `frontend/src/features/assistant/`.

## Why answers can be trusted (and their limits)
- **No invented statistics.** The system prompt requires every figure to come from a tool
  result, and tells the model the data is incomplete on purpose, so a fact it remembers is
  not presented as MatchIQ data. Coverage tools let it say exactly what is and isn't held.
- **No database access.** Tools call tested service functions with validated arguments;
  the model never writes SQL. Unknown tools, unknown fields and bad values are rejected
  and reported back to the model as errors.
- **Sports stay separate.** Cricket tools import only the cricket module and football
  tools only football (enforced by `tests/test_architecture.py`); a cricket tool given a
  footballer's id answers "not found".
- **Still AI-generated.** The model can misread a result or mix up namesakes. The page
  says so and links to the statistics pages, where every figure can be checked.

## Cost and abuse controls
| Control | Default | Setting |
|---|---|---|
| Questions per visitor (IP) per hour | 30 | `ASSISTANT_REQUESTS_PER_HOUR` |
| Claude calls per question | 8 | `ASSISTANT_MAX_STEPS` |
| Question length | 1,000 characters | — |
| Conversation sent per question | last 9 exchanges | — |
| Effort (how much the model thinks) | medium | `ASSISTANT_EFFORT` (low/medium/high) |
| Turn it off | on | `ASSISTANT_ENABLED=false` |

The system prompt and tool definitions are cached (prompt caching), so repeat questions
cost less. Token use is logged for every step (`assistant step: ... in=... out=...`).
The rate limit is kept in memory per server process.

If a request is declined by Anthropic's safety classifiers, the API retries it on a
fallback model automatically (`fallbacks: "default"`); a final refusal is shown as
"can't help with that".

## Privacy
Questions (and the earlier answers in the same conversation) are sent to Anthropic's API
to be answered. Nothing else about the visitor is sent. Conversations are not stored by
MatchIQ; they live in the browser tab until it is closed or "New conversation" is pressed.

## Setting it up
The assistant needs a Claude API account (the Claude Console — separate from a claude.ai
subscription; usage is billed there).

- **On your own computer:** sign in with Anthropic's CLI, `ant auth login` (no key to
  create; the backend picks the sign-in up). Install instructions:
  https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
- **Or with an API key** (also the right choice on a server): create one in the Claude
  Console and put `ANTHROPIC_API_KEY=...` in `backend/.env` (never committed).

Restart the backend afterwards. Without credentials the page explains what is missing.

## Tests
`backend/tests/test_assistant.py` replaces Claude with a scripted fake (no network, no
cost) and checks the loop, the request (model, caching, effort, fallbacks), every tool on
invented data, input validation, refusals, truncation, step and rate limits, and error
messages. `frontend/src/features/assistant/assistant.test.tsx` checks streaming, follow-up
context, errors and that Markdown from the model can never inject HTML.
