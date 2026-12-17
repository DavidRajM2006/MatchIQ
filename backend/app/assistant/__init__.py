"""AI assistant: answers questions in plain language using MatchIQ's own statistics.

Claude (Anthropic API) is given a fixed set of read-only tools that call the same
service functions as the REST API. The model never sees or writes SQL, and every
figure in an answer comes from a tool result.
"""
