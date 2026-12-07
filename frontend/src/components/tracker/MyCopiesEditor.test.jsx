// The My tracker card's copies editor: a draft over the viewer's own copies,
// saved whole by an explicit Save through PUT /api/me/copies/{id}, a refusal
// shown inline with the draft kept, and the entry's query refreshed so the
// page's read-only Copies section follows.
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

import MyCopiesEditor from "./MyCopiesEditor";
import { ToastProvider } from "../../hooks/useToast";

const COPIES = [
  {
    system_id: "C2",
    storefront: "GOG",
    ownership: "Wishlist",
    copy_format: "Digital",
    position: 2,
  },
  {
    system_id: "C1",
    storefront: "Steam",
    ownership: "Owned",
    copy_format: "Digital",
    price_paid: "19.99",
    price_currency: "USD",
    position: 1,
  },
];

function renderEditor(queryClient = new QueryClient(), copies = COPIES) {
  render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MyCopiesEditor ownerType="game" mediaId="G1" copies={copies} />
      </ToastProvider>
    </QueryClientProvider>,
  );
  return queryClient;
}

function respond(status, body) {
  return Promise.resolve({
    ok: status < 400,
    status,
    statusText: "",
    json: () => Promise.resolve(body),
  });
}

afterEach(() => vi.restoreAllMocks());

describe("MyCopiesEditor", () => {
  it("shows the viewer's copies in position order, with no Save until an edit", () => {
    renderEditor();
    const storefronts = screen
      .getAllByRole("combobox", { name: /^Storefront for/ })
      .map((s) => s.value);
    expect(storefronts).toEqual(["Steam", "GOG"]);
    expect(screen.queryByRole("button", { name: "Save copies" })).toBeNull();
  });

  it("saves the whole list to /api/me/copies and refreshes the entry", async () => {
    global.fetch = vi.fn(() => respond(200, { media_id: "G1", copies: [] }));
    const queryClient = renderEditor();
    const spy = vi.spyOn(queryClient, "invalidateQueries");

    fireEvent.click(screen.getByRole("button", { name: "Remove GOG" }));
    fireEvent.click(screen.getByRole("button", { name: "Save copies" }));

    await waitFor(() => expect(global.fetch).toHaveBeenCalledTimes(1));
    const [url, init] = global.fetch.mock.calls[0];
    expect(url).toBe("/api/me/copies/G1");
    expect(init.method).toBe("PUT");
    expect(JSON.parse(init.body)).toEqual({
      copies: [
        expect.objectContaining({
          system_id: "C1",
          storefront: "Steam",
          price_paid: 19.99,
          position: 1,
        }),
      ],
    });
    await waitFor(() =>
      expect(spy).toHaveBeenCalledWith({ queryKey: ["media-item", "game"] }),
    );
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "Save copies" })).toBeNull(),
    );
  });

  it("shows a refusal inline and keeps the draft", async () => {
    global.fetch = vi.fn(() =>
      respond(422, { detail: "Storefront: 'Nope' is not on its list" }),
    );
    renderEditor();

    fireEvent.click(screen.getByRole("button", { name: "Remove GOG" }));
    fireEvent.click(screen.getByRole("button", { name: "Save copies" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Storefront: 'Nope' is not on its list",
    );
    expect(screen.queryByRole("button", { name: "Remove GOG" })).toBeNull();
    expect(screen.getByRole("button", { name: "Save copies" })).toBeEnabled();
  });

  it("discards the draft back to the stored copies", () => {
    renderEditor();
    fireEvent.click(screen.getByRole("button", { name: "Remove GOG" }));
    fireEvent.click(screen.getByRole("button", { name: "Discard" }));
    expect(screen.getByRole("button", { name: "Remove GOG" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save copies" })).toBeNull();
  });

  it("an empty list saves as [] and clears the viewer's copies", async () => {
    global.fetch = vi.fn(() => respond(200, { media_id: "G1", copies: [] }));
    renderEditor(new QueryClient(), [COPIES[1]]);
    fireEvent.click(screen.getByRole("button", { name: "Remove Steam" }));
    fireEvent.click(screen.getByRole("button", { name: "Save copies" }));
    await waitFor(() => expect(global.fetch).toHaveBeenCalledTimes(1));
    expect(JSON.parse(global.fetch.mock.calls[0][1].body)).toEqual({ copies: [] });
  });
});
