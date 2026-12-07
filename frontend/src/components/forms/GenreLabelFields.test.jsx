// Frontend: the Genre Main / Genre Sub / Label section the eight
// GENRE_LABEL_TYPES share. The scope is the point: a value scoped to manga must
// not be offered on a movie, while an unscoped one is offered on both.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import GenreLabelFields from "./GenreLabelFields";

const SOURCES = {
  options: [
    { system_id: "o1", category: "Genre Main", value: "Shounen", scopes: ["manga"] },
    { system_id: "o2", category: "Genre Main", value: "Action", scopes: [] },
    { system_id: "o3", category: "Genre Sub", value: "Isekai", scopes: [] },
    { system_id: "o4", category: "Label", value: "必看", scopes: [] },
  ],
};

const BLANK = { genre_main: "", genre_sub: "", label: "" };

function renderFields(mediaType, onChange = vi.fn()) {
  render(
    <GenreLabelFields
      mediaType={mediaType}
      values={BLANK}
      onChange={onChange}
      sources={SOURCES}
    />,
  );
  return onChange;
}

// The three pickers render in GENRE_LABEL_FIELDS order.
async function openPicker(index) {
  await userEvent.click(screen.getAllByRole("combobox")[index]);
  return screen.getAllByRole("option").map((o) => o.textContent);
}

describe("GenreLabelFields", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders the three pickers under their labels", () => {
    renderFields("movie");
    expect(screen.getByText("Genre Main")).toBeInTheDocument();
    expect(screen.getByText("Genre Sub")).toBeInTheDocument();
    expect(screen.getByText("Label")).toBeInTheDocument();
    expect(screen.getAllByRole("combobox")).toHaveLength(3);
  });

  it("offers a manga-scoped genre on manga, alongside an unscoped one", async () => {
    renderFields("manga");
    const offered = await openPicker(0);
    expect(offered).toContain("Shounen");
    expect(offered).toContain("Action");
  });

  it("does not offer a manga-scoped genre on a movie", async () => {
    renderFields("movie");
    const offered = await openPicker(0);
    expect(offered).toContain("Action");
    expect(offered).not.toContain("Shounen");
  });

  it("keeps each picker to its own category", async () => {
    renderFields("manga");
    const offered = await openPicker(2);
    expect(offered).toContain("必看");
    expect(offered).not.toContain("Action");
    expect(offered).not.toContain("Isekai");
  });

  it("offers to replace all three from another entry of the franchise", async () => {
    const fetchMock = vi.fn(() =>
      Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve([
            { system_id: "m1", movie_name_cn: "前作", genre_main: "Action", label: "必看" },
          ]),
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const onChange = vi.fn();
    render(
      <GenreLabelFields
        mediaType="movie"
        values={{ genre_main: "Drama", genre_sub: "Noir", label: "" }}
        onChange={onChange}
        sources={SOURCES}
        franchiseId="f1"
        entryId="m2"
      />,
    );

    const picker = await screen.findByLabelText("Replace genres & labels from");
    expect(fetchMock.mock.calls[0][0]).toBe("/api/movies/?franchise_id=f1");
    await userEvent.selectOptions(picker, "m1");
    await waitFor(() => expect(onChange).toHaveBeenCalledTimes(3));
    expect(Object.fromEntries(onChange.mock.calls)).toEqual({
      genre_main: "Action",
      genre_sub: "",
      label: "必看",
    });
  });

  it("reports a pick under the field's form key", async () => {
    const onChange = renderFields("book");
    await openPicker(1);
    await userEvent.click(screen.getByRole("option", { name: "Isekai" }));
    expect(onChange).toHaveBeenLastCalledWith("genre_sub", "Isekai");
  });

  it("shows a compared media entry's tags under each field, marked against the form's", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        Promise.resolve({
          ok: true,
          json: () =>
            Promise.resolve([
              { system_id: "m1", movie_name_cn: "前作", genre_main: "Action, Drama", label: "必看" },
            ]),
        }),
      ),
    );
    const onChange = vi.fn();
    render(
      <GenreLabelFields
        mediaType="movie"
        values={{ genre_main: "Drama", genre_sub: "Noir", label: "" }}
        onChange={onChange}
        sources={SOURCES}
        franchiseId="f1"
        entryId="m2"
      />,
    );

    await userEvent.selectOptions(
      await screen.findByLabelText("Compare genres & labels with"),
      "m1",
    );
    const main = await waitFor(() => {
      const box = document.querySelector('[data-compare="genre_main"]');
      expect(box).not.toBeNull();
      return box;
    });
    // Drawn inside the Genre Main field, under its picker.
    expect(main.closest("label, div").parentElement.textContent).toContain("Genre Main");
    expect(within(main.querySelector('[data-run="Shared"]')).getByText("Drama")).toBeTruthy();
    expect(within(main.querySelector('[data-run="Only there"]')).getByText("Action")).toBeTruthy();
    const sub = document.querySelector('[data-compare="genre_sub"]');
    expect(within(sub.querySelector('[data-run="Only here"]')).getByText("Noir")).toBeTruthy();
    const label = document.querySelector('[data-compare="label"]');
    expect(within(label.querySelector('[data-run="Only there"]')).getByText("必看")).toBeTruthy();
    expect(onChange).not.toHaveBeenCalled();
  });
});
