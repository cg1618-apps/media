// Frontend: the viewer's own rating on the entity Modify forms.
//
// A person's, studio's, publisher's or character's rating is the viewer's
// own (user_rating), not a column: the form loads it from the record, and the
// record's one save request carries only a change, under `rating` - nothing
// goes to /api/me/ratings. Drawn only for a viewer who keeps a list
// (self.list) - the mirror case is the same viewer without it, and nothing
// else differs.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "../../hooks/useToast";
import CharacterModifyTab from "./CharacterModifyTab";
import PersonModifyTab from "./PersonModifyTab";
import PublisherModifyTab from "./PublisherModifyTab";
import StudioModifyTab from "./StudioModifyTab";

const viewer = { keepsList: true };
vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({
    has: (permission) => permission !== "self.list" || viewer.keepsList,
    visibleGatedTypes: [],
    user: { username: "cg1618" },
    modes: [],
  }),
}));

const PERSON = {
  system_id: "p1",
  public_id: 1,
  name_en: "Kana Hanazawa",
  name_cn: null,
  name_jp: null,
  name_alt: null,
  display_name_field: null,
  display_name: "Kana Hanazawa",
  gender: null,
  photo_file: null,
  roles: [{ role: "seiyuu", scope: "anime" }],
  my_rating: "A",
};

const STUDIO = {
  system_id: "s1",
  public_id: 1,
  name_en: "Sunrise",
  name_cn: null,
  name_jp: null,
  name_alt: null,
  display_name_field: null,
  display_name: "Sunrise",
  my_rating: null,
};

const PUBLISHER = {
  system_id: "b1",
  public_id: 1,
  name_en: "Kadokawa",
  name_cn: null,
  name_jp: null,
  name_alt: null,
  display_name_field: null,
  display_name: "Kadokawa",
  scopes: [],
  my_rating: "B",
};

const CHARACTER = {
  system_id: "c1",
  public_id: 1,
  name_en: "Spike Spiegel",
  name_cn: null,
  name_jp: null,
  name_alt: null,
  display_name_field: null,
  display_name: "Spike Spiegel",
  identities: [],
  my_rating: null,
};

const RECORDS = {
  "/api/person/p1": PERSON,
  "/api/studio/s1": STUDIO,
  "/api/publisher/b1": PUBLISHER,
  "/api/character/c1": CHARACTER,
};

function respond(url) {
  if (RECORDS[url]) return RECORDS[url];
  if (url.startsWith("/api/person/role-scopes")) return {};
  // The Modify editor's Related box: nothing related.
  if (url.endsWith("/related")) return [];
  if (url.startsWith("/api/studio/")) return [STUDIO];
  return [];
}

const calls = (method, prefix) =>
  fetch.mock.calls
    .filter(([url, o]) => (o?.method || "GET") === method && String(url).startsWith(prefix))
    .map(([url, o]) => ({ url: String(url), body: o?.body ? JSON.parse(o.body) : null }));

beforeEach(() => {
  viewer.keepsList = true;
  vi.stubGlobal("scrollTo", vi.fn());
  vi.stubGlobal(
    "fetch",
    vi.fn((url, options = {}) => {
      const u = String(url);
      let body;
      if (options.method === "PUT") {
        // The save answers the record with the rating it stored.
        const { rating, ...columns } = JSON.parse(options.body);
        body = { ...RECORDS[u], ...columns, ...(rating || {}) };
      } else {
        body = respond(u);
      }
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

function mount(ui) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>{ui}</ToastProvider>
    </QueryClientProvider>,
  );
}

const saves = (prefix) => calls("PUT", prefix);
const ratingPuts = () => calls("PUT", "/api/me/ratings/");

describe("entity Modify - the viewer's own rating", () => {
  it("loads a person's rating and sends only the change inside the save", async () => {
    const user = userEvent.setup();
    mount(<PersonModifyTab initialId="p1" />);
    const rating = await screen.findByLabelText("My Rating");
    await waitFor(() => expect(rating).toHaveValue("A"));

    await user.selectOptions(rating, "S");
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(saves("/api/person/")).toHaveLength(1));
    const body = saves("/api/person/")[0].body;
    expect(body.rating).toEqual({ my_rating: "S" });
    expect(body).not.toHaveProperty("my_rating");
    expect(ratingPuts()).toHaveLength(0);
    // The form now holds the saved value.
    await waitFor(() => expect(screen.getByLabelText("My Rating")).toHaveValue("S"));
  });

  it("sends no rating when the rating did not change", async () => {
    const user = userEvent.setup();
    mount(<PersonModifyTab initialId="p1" />);
    await waitFor(() => expect(screen.getByLabelText("My Rating")).toHaveValue("A"));
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(saves("/api/person/")).toHaveLength(1));
    expect(saves("/api/person/")[0].body).not.toHaveProperty("rating");
    expect(ratingPuts()).toHaveLength(0);
  });

  it("sends a second save's unchanged rating as no change", async () => {
    const user = userEvent.setup();
    mount(<PersonModifyTab initialId="p1" />);
    const rating = await screen.findByLabelText("My Rating");
    await waitFor(() => expect(rating).toHaveValue("A"));
    await user.selectOptions(rating, "S");
    await user.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(saves("/api/person/")).toHaveLength(1));
    await waitFor(() => expect(screen.getByRole("button", { name: "Save" })).toBeEnabled());

    await user.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(saves("/api/person/")).toHaveLength(2));
    expect(saves("/api/person/")[1].body).not.toHaveProperty("rating");
  });

  it("rates a studio with no rating yet", async () => {
    const user = userEvent.setup();
    mount(<StudioModifyTab initialId="s1" />);
    const rating = await screen.findByLabelText("My Rating");
    await user.selectOptions(rating, "B");
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(saves("/api/studio/")).toHaveLength(1));
    expect(saves("/api/studio/")[0]).toMatchObject({
      url: "/api/studio/s1",
      body: { rating: { my_rating: "B" } },
    });
    expect(ratingPuts()).toHaveLength(0);
  });

  it("clears a publisher's rating as null", async () => {
    const user = userEvent.setup();
    mount(<PublisherModifyTab initialId="b1" />);
    const rating = await screen.findByLabelText("My Rating");
    await waitFor(() => expect(rating).toHaveValue("B"));
    await user.selectOptions(rating, "");
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(saves("/api/publisher/")).toHaveLength(1));
    expect(saves("/api/publisher/")[0].body.rating).toEqual({ my_rating: null });
    expect(ratingPuts()).toHaveLength(0);
  });

  it("rates a character inside its save", async () => {
    const user = userEvent.setup();
    mount(<CharacterModifyTab initialId="c1" />);
    const rating = await screen.findByLabelText("My Rating");
    await user.selectOptions(rating, "A");
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(saves("/api/character/")).toHaveLength(1));
    expect(saves("/api/character/")[0].body.rating).toEqual({ my_rating: "A" });
    expect(ratingPuts()).toHaveLength(0);
  });

  it("is not offered to a viewer who keeps no list", async () => {
    viewer.keepsList = false;
    mount(<PersonModifyTab initialId="p1" />);
    expect(await screen.findByDisplayValue("Kana Hanazawa")).toBeInTheDocument();
    expect(screen.queryByLabelText("My Rating")).toBeNull();
  });
});
