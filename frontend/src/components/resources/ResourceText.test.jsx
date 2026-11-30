// An item body is plain text typed by an editor and read by everyone, so what
// matters is that its layout survives, its URLs link and leave the site
// safely, and nothing in it is interpreted as markup.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import ResourceText from "./ResourceText";

describe("ResourceText", () => {
  it("links a URL inside a sentence, keeping the words around it", () => {
    const { container } = render(
      <ResourceText>{"Read https://example.com/guide first."}</ResourceText>,
    );
    const link = screen.getByRole("link", { name: "https://example.com/guide" });
    expect(link).toHaveAttribute("href", "https://example.com/guide");
    expect(container).toHaveTextContent("Read https://example.com/guide first.");
  });

  it("opens links in a new tab without handing over the opener", () => {
    render(<ResourceText>{"https://example.com"}</ResourceText>);
    const link = screen.getByRole("link", { name: "https://example.com" });
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("links every URL, and leaves trailing punctuation outside the link", () => {
    render(
      <ResourceText>
        {"See http://a.example.org, then (https://b.example.org/x_(y)) too."}
      </ResourceText>,
    );
    expect(screen.getByRole("link", { name: "http://a.example.org" })).toHaveAttribute(
      "href",
      "http://a.example.org",
    );
    expect(screen.getByRole("link", { name: "https://b.example.org/x_(y)" })).toHaveAttribute(
      "href",
      "https://b.example.org/x_(y)",
    );
  });

  it("keeps newlines and spacing as typed", () => {
    const { container } = render(<ResourceText>{"one\n\n  two"}</ResourceText>);
    const body = container.firstChild;
    expect(body.textContent).toBe("one\n\n  two");
    expect(body.className).toContain("whitespace-pre-wrap");
  });

  it("shows Markdown and HTML as the characters typed", () => {
    const { container } = render(
      <ResourceText>{'**bold** [x](https://e.example) <img src="x" onerror="alert(1)">'}</ResourceText>,
    );
    expect(container.querySelector("strong")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
    expect(container).toHaveTextContent('**bold** [x](https://e.example) <img src="x"');
  });

  it("links only http and https", () => {
    const { container } = render(
      <ResourceText>{"javascript:alert(1) and ftp://x.example and https://ok.example"}</ResourceText>,
    );
    // The mirror: the https URL in the same text does link, so the absence of
    // the others is the matcher refusing them.
    const hrefs = [...container.querySelectorAll("a")].map((a) => a.getAttribute("href"));
    expect(hrefs).toEqual(["https://ok.example"]);
  });
});
