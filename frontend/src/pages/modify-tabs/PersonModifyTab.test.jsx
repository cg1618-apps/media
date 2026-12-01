// Person Modify tab: the picker opens on the All tab, which lists every
// person - including one holding no type - and a type sub-tab lists everyone
// holding that role up front (like the system options grid), by display name, and the
// search box filters that list across all four name fields.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { MemoryRouter } from "react-router-dom";

import { PageTitleProvider } from "../../contexts/PageTitleContext";
import { ToastProvider, useToast } from "../../hooks/useToast";
import PersonModifyTab from "./PersonModifyTab";

const DIRECTORS = [
  {
    system_id: "p1",
    name_en: "Hayao Miyazaki",
    name_cn: null,
    name_jp: "宮崎駿",
    name_alt: null,
    display_name_field: null,
    display_name: "Hayao Miyazaki",
    gender: null,
    my_rating: null,
    photo_file: null,
    mal_id: 1870,
    mal_link: "https://myanimelist.net/people/1870",
    imdb_id: "nm0594503",
    imdb_link: "https://www.imdb.com/name/nm0594503/",
    credit_count: 3,
    roles: [{ role: "director", scope: "anime" }],
  },
  {
    system_id: "p2",
    name_en: "Mamoru Hosoda",
    name_cn: null,
    name_jp: "細田守",
    name_alt: null,
    display_name_field: null,
    display_name: "Mamoru Hosoda",
    gender: null,
    my_rating: null,
    photo_file: null,
    credit_count: 1,
    roles: [{ role: "director", scope: "anime" }],
  },
  {
    system_id: "p3",
    name_en: "Makoto Shinkai",
    name_cn: null,
    name_jp: "新海誠",
    name_alt: null,
    display_name_field: null,
    display_name: "Makoto Shinkai",
    gender: null,
    my_rating: null,
    photo_file: null,
    credit_count: 2,
    roles: [{ role: "director", scope: "anime-movie" }],
  },
  {
    system_id: "p4",
    name_en: "Christopher Nolan",
    name_cn: null,
    name_jp: null,
    name_alt: null,
    display_name_field: null,
    display_name: "Christopher Nolan",
    gender: null,
    my_rating: null,
    photo_file: null,
    credit_count: 5,
    roles: [{ role: "director", scope: "movie" }],
  },
];

// Nothing requires a person to hold a type, and such a person is reachable
// only from the All tab.
const UNTYPED = {
  system_id: "p5",
  name_en: "Yurika Kubo",
  name_cn: null,
  name_jp: "久保ユリカ",
  name_alt: null,
  display_name_field: null,
  display_name: "Yurika Kubo",
  gender: null,
  my_rating: null,
  photo_file: null,
  credit_count: 0,
  roles: [],
};

const ROLE_SCOPES = {
  director: ["anime", "anime-movie", "movie"],
  producer: ["anime"],
};

// A person credited twice on one entry (director and writer) is in two
// groups; the fallback picker lists the entry once.
const P1_ENTRIES = {
  groups: [
    {
      media_type: "anime-movie",
      role: "director",
      entries: [
        { system_id: "m1", display_name: "Spirited Away", release_date: "2001-07-20" },
      ],
    },
    {
      media_type: "anime-movie",
      role: "screenplay",
      entries: [
        { system_id: "m1", display_name: "Spirited Away", release_date: "2001-07-20" },
        { system_id: "m2", display_name: "Totoro", release_date: null },
      ],
    },
  ],
};

function respond(url) {
  if (url === "/api/person/p1/entries") return P1_ENTRIES;
  if (url.startsWith("/api/person/p1")) return DIRECTORS[0];
  if (url.startsWith("/api/person/role-scopes")) return ROLE_SCOPES;
  if (url.startsWith("/api/person/?role=director")) return DIRECTORS;
  if (url === "/api/person/") return [...DIRECTORS, UNTYPED];
  if (url.startsWith("/api/person/")) return [];
  return [];
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn((url, options = {}) =>
      Promise.resolve({
        ok: true,
        status: 200,
        json: () =>
          Promise.resolve(
            options.method === "PUT"
              ? { ...DIRECTORS[0], ...JSON.parse(options.body) }
              : respond(String(url)),
          ),
      }),
    ),
  );
});
afterEach(() => vi.unstubAllGlobals());

function mount(props = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <PersonModifyTab {...props} />
      </ToastProvider>
    </QueryClientProvider>,
  );
}

it("opens on the All tab, listing people who hold no type", async () => {
  const user = userEvent.setup();
  mount();
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Yurika Kubo" })).toBeInTheDocument(),
  );
  expect(screen.getByRole("button", { name: "Hayao Miyazaki" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /All/ }).className).toContain("border-brand");
  // All is not a role, so it offers no scope filter.
  expect(screen.queryByRole("button", { name: "anime-movie" })).not.toBeInTheDocument();

  // The mirror case: a type tab does not list the untyped person.
  await user.click(screen.getByRole("button", { name: /Director/ }));
  await waitFor(() =>
    expect(screen.queryByRole("button", { name: "Yurika Kubo" })).not.toBeInTheDocument(),
  );
  expect(screen.getByRole("button", { name: "Hayao Miyazaki" })).toBeInTheDocument();
});

it("lists everyone in the sub-tab's role by display name before anything is typed", async () => {
  const user = userEvent.setup();
  mount();
  await user.click(await screen.findByRole("button", { name: /Director/ }));
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Hayao Miyazaki" }),
    ).toBeInTheDocument(),
  );
  expect(
    screen.getByRole("button", { name: "Mamoru Hosoda" }),
  ).toBeInTheDocument();
  // Display name only - no credit-count subtitle in the grid.
  expect(screen.queryByText("3 credits")).not.toBeInTheDocument();
});

it("filters the list by a non-displayed name field (e.g. Japanese)", async () => {
  const user = userEvent.setup();
  mount();
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Hayao Miyazaki" }),
    ).toBeInTheDocument(),
  );
  await user.type(
    screen.getByPlaceholderText("Search people to modify..."),
    "宮崎",
  );
  await waitFor(() =>
    expect(
      screen.queryByRole("button", { name: "Mamoru Hosoda" }),
    ).not.toBeInTheDocument(),
  );
  expect(
    screen.getByRole("button", { name: "Hayao Miyazaki" }),
  ).toBeInTheDocument();
});

it("filters the list to the scopes ticked, matching any one of them", async () => {
  const user = userEvent.setup();
  mount();
  await user.click(await screen.findByRole("button", { name: /Director/ }));
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Hayao Miyazaki" }),
    ).toBeInTheDocument(),
  );

  // One scope: only the people holding the sub-tab's role in it.
  await user.click(screen.getByRole("button", { name: "anime-movie" }));
  await waitFor(() =>
    expect(
      screen.queryByRole("button", { name: "Hayao Miyazaki" }),
    ).not.toBeInTheDocument(),
  );
  expect(
    screen.getByRole("button", { name: "Makoto Shinkai" }),
  ).toBeInTheDocument();

  // A second scope widens the list - in scope for EITHER is enough.
  await user.click(screen.getByRole("button", { name: "anime" }));
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Hayao Miyazaki" }),
    ).toBeInTheDocument(),
  );
  expect(
    screen.getByRole("button", { name: "Makoto Shinkai" }),
  ).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "Christopher Nolan" }),
  ).not.toBeInTheDocument();

  // Unticking every scope goes back to showing everyone.
  await user.click(screen.getByRole("button", { name: "anime-movie" }));
  await user.click(screen.getByRole("button", { name: "anime" }));
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Christopher Nolan" }),
    ).toBeInTheDocument(),
  );
});

it("offers no scope filter for a role with a single legal scope", async () => {
  const user = userEvent.setup();
  mount();
  await user.click(await screen.findByRole("button", { name: /Director/ }));
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "anime-movie" }),
    ).toBeInTheDocument(),
  );
  await user.click(screen.getByRole("button", { name: /Producer/ }));
  await waitFor(() =>
    expect(
      screen.queryByRole("button", { name: "anime-movie" }),
    ).not.toBeInTheDocument(),
  );
  expect(screen.queryByRole("button", { name: "anime" })).not.toBeInTheDocument();
});

// Same reason as the Studio tab: the toast sits at the top of a long form.
it("scrolls to the top after a successful save", async () => {
  const user = userEvent.setup();
  const scrollTo = vi.fn();
  vi.stubGlobal("scrollTo", scrollTo);
  mount();
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Hayao Miyazaki" }),
    ).toBeInTheDocument(),
  );
  await user.click(screen.getByRole("button", { name: "Hayao Miyazaki" }));
  await waitFor(() =>
    expect(screen.getByDisplayValue("Hayao Miyazaki")).toBeInTheDocument(),
  );

  await user.click(screen.getByRole("button", { name: "Save" }));

  await waitFor(() => expect(scrollTo).toHaveBeenCalledWith(0, 0));
});

// /modify?id=<system_id>&type=person hands the id in as initialId.
it("opens the editor for initialId without a pick", async () => {
  mount({ initialId: "p1" });
  await waitFor(() =>
    expect(screen.getByDisplayValue("Hayao Miyazaki")).toBeInTheDocument(),
  );
  expect(fetch).toHaveBeenCalledWith("/api/person/p1", expect.anything());
});

// My rating is the viewer's own: a viewer who keeps no list - this file's -
// is not offered it (EntityRating.test.jsx has a list keeper's).
it("offers gender as a closed select of 男 and 女, and no rating", async () => {
  mount({ initialId: "p1" });
  const gender = await screen.findByLabelText("Gender");
  expect([...gender.options].map((o) => o.value)).toEqual(["", "男", "女"]);
  expect(screen.queryByLabelText("My Rating")).not.toBeInTheDocument();
});

it("picks a photo fallback from the person's entries, once each, and saves it", async () => {
  vi.stubGlobal("scrollTo", vi.fn());
  const user = userEvent.setup();
  mount({ initialId: "p1" });
  const picker = await screen.findByLabelText("Photo fallback");
  await waitFor(() => expect(picker.options).toHaveLength(3));
  expect([...picker.options].map((o) => o.textContent)).toEqual([
    "— Auto (latest with cover) —",
    "Spirited Away (2001) [anime-movie]",
    "Totoro [anime-movie]",
  ]);

  await user.selectOptions(picker, "m2");
  await user.click(screen.getByRole("button", { name: "Save" }));

  await waitFor(() =>
    expect(fetch).toHaveBeenCalledWith(
      "/api/person/p1",
      expect.objectContaining({ method: "PUT" }),
    ),
  );
  const [, init] = fetch.mock.calls.find(([, o]) => o?.method === "PUT");
  expect(JSON.parse(init.body)).toMatchObject({ photo_fallback_entry_id: "m2" });
  expect(JSON.parse(init.body)).not.toHaveProperty("my_rating");
});

it("loads the MAL link and sends the edited one on save", async () => {
  vi.stubGlobal("scrollTo", vi.fn());
  const user = userEvent.setup();
  mount({ initialId: "p1" });
  const mal = await screen.findByPlaceholderText("https://myanimelist.net/people/...");
  expect(mal).toHaveValue("https://myanimelist.net/people/1870");

  await user.clear(mal);
  await user.type(mal, "https://myanimelist.net/people/1871");
  await user.click(screen.getByRole("button", { name: "Save" }));

  await waitFor(() =>
    expect(fetch).toHaveBeenCalledWith(
      "/api/person/p1",
      expect.objectContaining({ method: "PUT" }),
    ),
  );
  const [, init] = fetch.mock.calls.find(([, o]) => o?.method === "PUT");
  expect(JSON.parse(init.body)).toMatchObject({
    mal_link: "https://myanimelist.net/people/1871",
  });
});

it("loads the IMDb link and sends the edited one on save", async () => {
  vi.stubGlobal("scrollTo", vi.fn());
  const user = userEvent.setup();
  mount({ initialId: "p1" });
  const imdb = await screen.findByPlaceholderText("https://www.imdb.com/name/...");
  expect(imdb).toHaveValue("https://www.imdb.com/name/nm0594503/");

  await user.clear(imdb);
  await user.type(imdb, "https://www.imdb.com/name/nm0000001/");
  await user.click(screen.getByRole("button", { name: "Save" }));

  await waitFor(() =>
    expect(fetch).toHaveBeenCalledWith(
      "/api/person/p1",
      expect.objectContaining({ method: "PUT" }),
    ),
  );
  const [, init] = fetch.mock.calls.find(([, o]) => o?.method === "PUT");
  expect(JSON.parse(init.body)).toMatchObject({
    imdb_link: "https://www.imdb.com/name/nm0000001/",
    // The MAL link beside it is sent untouched.
    mal_link: "https://myanimelist.net/people/1870",
  });
});

// The browser tab names the record being edited - its saved name, not the
// one being typed - and returns to the route's title when the editor closes.
it("titles the tab with a pencil and the person's saved name", async () => {
  vi.stubGlobal("scrollTo", vi.fn());
  vi.stubGlobal(
    "fetch",
    vi.fn((url, options = {}) => {
      const body =
        options.method === "PUT"
          ? (() => {
              const sent = JSON.parse(options.body);
              return { ...DIRECTORS[0], ...sent, display_name: sent.name_en };
            })()
          : respond(String(url));
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
    }),
  );
  const user = userEvent.setup();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/modify"]}>
        <PageTitleProvider>
          <ToastProvider>
            <PersonModifyTab initialId="p1" />
          </ToastProvider>
        </PageTitleProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );

  await waitFor(() => expect(document.title).toBe("✎ Hayao Miyazaki"));

  const name = screen.getByDisplayValue("Hayao Miyazaki");
  await user.clear(name);
  await user.type(name, "Miyazaki Hayao");
  // Typing does not retitle the tab; only a save does.
  expect(document.title).toBe("✎ Hayao Miyazaki");

  await user.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(document.title).toBe("✎ Miyazaki Hayao"));

  await user.click(screen.getByRole("button", { name: /Back/ }));
  await waitFor(() => expect(document.title).toBe("Modify Entry"));
});


// Content rating loads as stored and the PUT sends the edited value.
it("loads the content rating and sends the edited one on save", async () => {
  vi.stubGlobal("scrollTo", vi.fn());
  const user = userEvent.setup();
  mount({ initialId: "p1" });
  const select = await screen.findByLabelText("Content rating");
  expect(select).toHaveValue("normal");
  expect([...select.options].map((o) => o.textContent)).toEqual([
    "Normal", "Borderline (15+)", "Unrestricted (18+)",
  ]);

  await user.selectOptions(select, "borderline");
  await user.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() =>
    expect(fetch).toHaveBeenCalledWith(
      "/api/person/p1",
      expect.objectContaining({ method: "PUT" }),
    ),
  );
  const [, init] = fetch.mock.calls.find(([, o]) => o?.method === "PUT");
  expect(JSON.parse(init.body)).toMatchObject({ content_rating: "borderline" });
});


// The content labels sit beside the content rating in the Profile section,
// load from the person as stored, and are PUT to the person's label endpoint
// after the person itself has saved.
it("loads the person's content labels and saves the edited set after the person", async () => {
  vi.stubGlobal("scrollTo", vi.fn());
  const LABELS = [
    { system_id: "l1", key: "nsfw", label: "NSFW", description: "" },
    { system_id: "l2", key: "ecchi", label: "輕微色情", description: "" },
    { system_id: "l3", key: "erotica", label: "擦邊肉番", description: "" },
  ];
  const labelled = { ...DIRECTORS[0], content_labels: [{ key: "nsfw", label: "NSFW" }] };
  vi.stubGlobal(
    "fetch",
    vi.fn((url, options = {}) => {
      const path = String(url);
      let body;
      if (path === "/api/content-labels/") body = LABELS;
      else if (path.startsWith("/api/content-labels/person/")) body = JSON.parse(options.body).label_keys;
      else if (options.method === "PUT") body = { ...labelled, ...JSON.parse(options.body) };
      else if (path.startsWith("/api/person/p1") && !path.endsWith("/entries")) body = labelled;
      else body = respond(path);
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });
    }),
  );
  const user = userEvent.setup();
  mount({ initialId: "p1" });

  const erotica = await screen.findByRole("checkbox", { name: "擦邊肉番" });
  expect(screen.getByRole("checkbox", { name: "NSFW" })).toBeChecked();
  expect(erotica).not.toBeChecked();
  // Beside the content rating, in the Profile section.
  const rating = screen.getByLabelText("Content rating");
  expect(rating.closest(".grid")).toContainElement(erotica);

  await user.click(erotica);
  await user.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() =>
    expect(fetch).toHaveBeenCalledWith(
      "/api/content-labels/person/p1",
      expect.objectContaining({ method: "PUT" }),
    ),
  );
  const puts = fetch.mock.calls.filter(([, o]) => o?.method === "PUT").map(([u]) => u);
  expect(puts.indexOf("/api/person/p1")).toBeLessThan(puts.indexOf("/api/content-labels/person/p1"));
  const [, init] = fetch.mock.calls.find(([u]) => u === "/api/content-labels/person/p1");
  expect(JSON.parse(init.body).label_keys.sort()).toEqual(["erotica", "nsfw"]);
  expect(await screen.findByRole("checkbox", { name: "擦邊肉番" })).toBeChecked();
});

// "Save" saves and fetches nothing; "Save & Replace" then runs the person's
// autofill (MAL, then TMDB) and shows what it wrote.
describe("Save and Save & Replace", () => {
  // ToastProvider renders nothing; this lists what it holds, by type.
  function Toasts() {
    const { toasts } = useToast();
    return toasts.map((t) => <p key={t.id}>{`${t.type}: ${t.message}`}</p>);
  }
  function mountWithToasts() {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
      <QueryClientProvider client={client}>
        <ToastProvider>
          <PersonModifyTab initialId="p1" />
          <Toasts />
        </ToastProvider>
      </QueryClientProvider>,
    );
  }
  function withAutofill(body) {
    const base = fetch;
    vi.stubGlobal(
      "fetch",
      vi.fn((url, options = {}) =>
        String(url).endsWith("/autofill") && options.method === "POST"
          ? Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) })
          : base(url, options),
      ),
    );
  }
  const autofills = () =>
    fetch.mock.calls.filter(([u, o]) => String(u).endsWith("/autofill") && o?.method === "POST");

  it("Save PUTs and asks for no autofill", async () => {
    vi.stubGlobal("scrollTo", vi.fn());
    withAutofill({});
    const user = userEvent.setup();
    mountWithToasts();
    await screen.findByDisplayValue("Hayao Miyazaki");
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(screen.getByText("success: Person updated.")).toBeInTheDocument());
    expect(autofills()).toHaveLength(0);
  });

  it("Save & Replace autofills after the save, green when nothing failed", async () => {
    vi.stubGlobal("scrollTo", vi.fn());
    withAutofill({ ...DIRECTORS[0], gender: "男", autofill_warnings: [] });
    const user = userEvent.setup();
    mountWithToasts();
    await screen.findByDisplayValue("Hayao Miyazaki");
    await user.click(screen.getByRole("button", { name: "Save & Replace" }));

    await waitFor(() => expect(autofills()).toHaveLength(1));
    expect(autofills()[0][0]).toBe("/api/person/p1/autofill");
    expect(await screen.findByText("success: Person updated and autofilled.")).toBeInTheDocument();
  });

  it("Save & Replace names a failed source", async () => {
    vi.stubGlobal("scrollTo", vi.fn());
    withAutofill({ ...DIRECTORS[0], autofill_warnings: ["TMDB: fetch failed (timeout)"] });
    const user = userEvent.setup();
    mountWithToasts();
    await screen.findByDisplayValue("Hayao Miyazaki");
    await user.click(screen.getByRole("button", { name: "Save & Replace" }));

    expect(
      await screen.findByText("warning: Person saved, but: TMDB: fetch failed (timeout)"),
    ).toBeInTheDocument();
  });
});
