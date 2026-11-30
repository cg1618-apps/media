# A Resources item's body is plain text with linked URLs

An item on the Resources page (`/resources`) is one plain-text `content` field
plus an optional `title`. `ResourceText` renders it with its whitespace kept
and every `http://` / `https://` URL turned into a link.

- **Chosen over Markdown**, which the page used first, at the owner's
  request: a resource is a note written as plain text, and the one thing it
  needs from a renderer is that a URL is a link. No stored item used Markdown
  syntax, and plain text shows what was typed, so the editor needs no
  Write / Preview switch.
- **A link still sits inside a sentence**, which is what Markdown was chosen
  for: a URL typed in the prose links where it stands. Only link text that
  differs from the URL is lost.
- **Safe by construction.** The body is rendered as React text nodes, never as
  HTML, and only `http(s)` URLs are matched, so a `javascript:` URL stays
  text. Every link opens in a new tab with `rel="noopener noreferrer"`.
- **Rejected: keeping `react-markdown`** and styling it to preserve line
  breaks. It kept a ~175 kB route chunk and a renderer whose features nothing
  used, for the one thing a regular expression does.
- **No migration.** No stored item used Markdown syntax, so every row reads
  the same as plain text.
