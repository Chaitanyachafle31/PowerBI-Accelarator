"""Comment- and string-safe DAX lexical sanitizer."""

from __future__ import annotations


def strip_dax_noise(expression: str) -> str:
    """Strip DAX comments, double-quoted string literals, and single-quoted table names.

    Replaces:
    - Line comments (`// ...` and `-- ...`) with a single space/newline
    - Block comments (`/* ... */`) with a single space
    - Double-quoted string literals (`"..."`, with `""` escaped quotes) with `""`
    - Single-quoted table identifiers (`'...'`, with `''` escaped quotes) with `''`

    This preserves operators, function names, parentheses, and column references
    `[Column]` so regex-based deterministic rules avoid false positives inside
    strings, comments, or table names (e.g., `"N/A"`, `// a / b`, `'Cost/Unit'[Amt]`).
    """
    if not expression:
        return ""

    out: list[str] = []
    i = 0
    n = len(expression)

    while i < n:
        ch = expression[i]
        nxt = expression[i + 1] if i + 1 < n else ""

        # Block comment: /* ... */
        if ch == "/" and nxt == "*":
            end = expression.find("*/", i + 2)
            out.append(" ")
            i = n if end == -1 else end + 2
            continue

        # Line comments: // ... or -- ...
        if (ch == "/" and nxt == "/") or (ch == "-" and nxt == "-"):
            end = expression.find("\n", i + 2)
            if end == -1:
                break
            out.append("\n")
            i = end + 1
            continue

        # Double-quoted string literal: "..." (escaped quote is "")
        if ch == '"':
            i += 1
            while i < n:
                if expression[i] == '"':
                    if i + 1 < n and expression[i + 1] == '"':
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            out.append('""')
            continue

        # Single-quoted table identifier: '...' (escaped quote is '')
        if ch == "'":
            i += 1
            while i < n:
                if expression[i] == "'":
                    if i + 1 < n and expression[i + 1] == "'":
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            out.append("''")
            continue

        out.append(ch)
        i += 1

    return "".join(out)
