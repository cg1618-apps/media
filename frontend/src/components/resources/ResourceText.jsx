// Frontend: renders one Resources item's body - plain text, laid out as typed,
// with every http(s) URL in it turned into a link.
//
// The text is rendered as React text nodes, never as HTML, so nothing in a body
// is interpreted as markup. Only http:// and https:// are matched, so a
// `javascript:` URL stays text.
const URL_RE = /https?:\/\/[^\s<>"]+/g;
// Sentence punctuation typed straight after a URL is not part of it.
const TRAILING = /[.,;:!?'"\]]$/;

// A trailing ")" belongs to the URL only while it closes a "(" inside it, so
// "(see https://x/a_(b))" keeps "a_(b)" and drops the outer ")".
function trimUrl(raw) {
  let url = raw;
  for (;;) {
    if (TRAILING.test(url)) {
      url = url.slice(0, -1);
    } else if (url.endsWith(")") && url.split(")").length > url.split("(").length) {
      url = url.slice(0, -1);
    } else {
      return url;
    }
  }
}

// Splits text into strings and `{ url }` parts.
function splitLinks(text) {
  const parts = [];
  let last = 0;
  for (const match of text.matchAll(URL_RE)) {
    const url = trimUrl(match[0]);
    if (match.index > last) parts.push(text.slice(last, match.index));
    parts.push({ url });
    last = match.index + url.length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}

const LINK_CLS = "text-brand underline underline-offset-2 hover:text-brand-hover";

export default function ResourceText({ children }) {
  const parts = splitLinks(children || "");
  return (
    <div className="text-sm text-text leading-relaxed break-words whitespace-pre-wrap">
      {parts.map((part, i) =>
        typeof part === "string" ? (
          part
        ) : (
          // Every link leaves the site: a resource is a pointer somewhere else.
          <a key={i} href={part.url} target="_blank" rel="noopener noreferrer" className={LINK_CLS}>
            {part.url}
          </a>
        ),
      )}
    </div>
  );
}
