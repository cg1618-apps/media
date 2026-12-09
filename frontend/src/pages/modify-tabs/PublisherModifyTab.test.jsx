// Publisher Modify tab: the picker lists every publisher up front (like the
// Studio tab it is modelled on), the search box filters that list across all
// four name fields (not just the displayed one), the save button enforces the
// at-least-one-name rule, and the PUT body carries the whole record.
//
// One deliberate divergence from StudioModifyTab: no MAL fields (a publisher
// has no MAL record).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { ToastProvider, useToast } from "../../hooks/useToast";
import PublisherModifyTab from "./PublisherModifyTab";

const PUBLISHERS = [
  {
    system_id: "p1",
    name_en: "Bandai Namco",
    name_cn: null,
    name_jp: "バンダイナムコ",
    name_alt: null,
    display_name_field: null,
    display_name: "Bandai Namco",
    credit_count: 5,
    logo_file: null,
    my_rating: null,
    founded_date: null,
    defunct_date: null,
    country: null,
    website_url: null,
    remark: null,
    scopes: ["game"],
  },
  {
    system_id: "p2",
    name_en: "Muse Communication",
    name_cn: "木棉花",
    name_jp: null,
    name_alt: null,
    display_name_field: "cn",
    display_name: "木棉花",
    credit_count: 2,
    logo_file: null,
    my_rating: null,
    founded_date: null,
    defunct_date: null,
    country: null,
    website_url: null,
    remark: null,
    scopes: ["anime"],
  },
];

function respond(url) {
  if (url.startsWith("/api/options/Country")) {
    return [{ value: "Japan" }, { value: "Taiwan" }];
  }
  if (url.startsWith("/api/publisher/p1")) return PUBLISHERS[0];
  if (url.startsWith("/api/publisher/")) return PUBLISHERS;
  return [];
}

let lastPut;

beforeEach(() => {
  lastPut = null;
  vi.stubGlobal(
    "fetch",
    vi.fn((url, options = {}) => {
      if (options.method === "PUT") {
        lastPut = { url: String(url), body: JSON.parse(options.body) };
        return Promise.resolve({
          ok: true,
          status: 200,
          json: () =>
            Promise.resolve({ ...PUBLISHERS[0], ...JSON.parse(options.body) }),
        });
      }
      return Promise.resolve({
        ok: true,
        status: 200,
        json: () => Promise.resolve(respond(String(url))),
      });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

function mount(props = {}) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <PublisherModifyTab {...props} />
      </ToastProvider>
    </QueryClientProvider>,
  );
}

it("lists every publisher by display name before anything is typed", async () => {
  mount();
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Bandai Namco" }),
    ).toBeInTheDocument(),
  );
  expect(screen.getByRole("button", { name: "木棉花" })).toBeInTheDocument();
});

it("narrows the list to the publishers offered on the ticked scope", async () => {
  const user = userEvent.setup();
  mount();
  await user.click(await screen.findByRole("button", { name: "game" }));
  await waitFor(() =>
    expect(screen.queryByRole("button", { name: "木棉花" })).not.toBeInTheDocument(),
  );
  expect(screen.getByRole("button", { name: "Bandai Namco" })).toBeInTheDocument();
});

it("filters the list by a non-displayed name field", async () => {
  const user = userEvent.setup();
  mount();
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Bandai Namco" }),
    ).toBeInTheDocument(),
  );
  await user.type(
    screen.getByPlaceholderText("Search publishers to modify..."),
    "Muse Communication",
  );
  await waitFor(() =>
    expect(
      screen.queryByRole("button", { name: "Bandai Namco" }),
    ).not.toBeInTheDocument(),
  );
  expect(screen.getByRole("button", { name: "木棉花" })).toBeInTheDocument();
});

it("disables save once every name is cleared", async () => {
  const user = userEvent.setup();
  mount();
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Bandai Namco" }),
    ).toBeInTheDocument(),
  );
  await user.click(screen.getByRole("button", { name: "Bandai Namco" }));

  await waitFor(() =>
    expect(screen.getByDisplayValue("Bandai Namco")).toBeInTheDocument(),
  );
  const saveButton = screen.getByRole("button", { name: "Save" });
  expect(saveButton).not.toBeDisabled();

  await user.clear(screen.getByDisplayValue("Bandai Namco"));
  await user.clear(screen.getByDisplayValue("バンダイナムコ"));

  expect(
    screen.getByText("A publisher needs at least one name."),
  ).toBeInTheDocument();
  expect(saveButton).toBeDisabled();
});

it("PUTs the edited record to the publisher endpoint", async () => {
  const user = userEvent.setup();
  mount();
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Bandai Namco" }),
    ).toBeInTheDocument(),
  );
  await user.click(screen.getByRole("button", { name: "Bandai Namco" }));
  await waitFor(() =>
    expect(screen.getByDisplayValue("Bandai Namco")).toBeInTheDocument(),
  );

  const enField = screen.getByDisplayValue("Bandai Namco");
  await user.clear(enField);
  await user.type(enField, "Bandai Namco Entertainment");
  await user.click(screen.getByRole("button", { name: "Save" }));

  await waitFor(() => expect(lastPut).not.toBeNull());
  expect(lastPut.url).toBe("/api/publisher/p1");
  expect(lastPut.body.name_en).toBe("Bandai Namco Entertainment");
  expect(lastPut.body.name_jp).toBe("バンダイナムコ");
  // A publisher has no MAL record; the form must not invent those columns.
  expect(lastPut.body).not.toHaveProperty("mal_id");
  // My rating is the viewer's own, sent under `rating` by a list keeper
  // only (EntityRating.test.jsx).
  expect(lastPut.body).not.toHaveProperty("my_rating");
  expect(lastPut.body).not.toHaveProperty("rating");
  expect(lastPut.body).not.toHaveProperty("mal_link");
});

// The scope pills are the only place a publisher's media types can be
// corrected: the migration seeded them from usage, and two of the 32 rows were
// seeded from an inference (spec Decision G). PUT replaces the set wholesale,
// so the form has to send the pills' current value, not omit them.
it("round-trips the scope pills through the PUT body", async () => {
  const user = userEvent.setup();
  mount();
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Bandai Namco" }),
    ).toBeInTheDocument(),
  );
  await user.click(screen.getByRole("button", { name: "Bandai Namco" }));
  await waitFor(() =>
    expect(screen.getByDisplayValue("Bandai Namco")).toBeInTheDocument(),
  );

  await user.click(screen.getByRole("button", { name: "Manga" }));
  await user.click(screen.getByRole("button", { name: "Save" }));

  await waitFor(() => expect(lastPut).not.toBeNull());
  expect(lastPut.body.scopes).toEqual(["manga", "game"]);
});

// An empty country stays empty: the editor seeds no value it would then write
// back on save.
it("does not seed a country", async () => {
  const user = userEvent.setup();
  mount();
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Bandai Namco" }),
    ).toBeInTheDocument(),
  );
  await user.click(screen.getByRole("button", { name: "Bandai Namco" }));
  await waitFor(() =>
    expect(screen.getByDisplayValue("Bandai Namco")).toBeInTheDocument(),
  );
  expect(screen.queryByDisplayValue("Japan")).not.toBeInTheDocument();
});

// /modify?id=<system_id>&type=publisher (the detail page's Edit button) hands
// the id in as initialId.
it("opens the editor for initialId without a pick", async () => {
  mount({ initialId: "p1" });
  await waitFor(() =>
    expect(screen.getByDisplayValue("Bandai Namco")).toBeInTheDocument(),
  );
  expect(
    screen.queryByPlaceholderText("Search publishers to modify..."),
  ).not.toBeInTheDocument();
});

// The single Country field suggests the "Country" common options as it is
// typed into, and saves whatever was typed - a pick or a country the list
// does not hold. No chip row of quick picks.
it("suggests the Country common options and saves what is typed", async () => {
  const user = userEvent.setup();
  mount({ initialId: "p1" });
  await waitFor(() =>
    expect(screen.getByDisplayValue("Bandai Namco")).toBeInTheDocument(),
  );
  const country = screen.getByRole("combobox", { name: "Country" });
  await user.click(country);
  expect(await screen.findByRole("option", { name: "Japan" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Japan" })).toBeNull();
  await user.click(screen.getByRole("option", { name: "Taiwan" }));
  expect(country).toHaveValue("Taiwan");

  await user.clear(country);
  await user.type(country, "Korea");
  await user.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(lastPut).not.toBeNull());
  expect(lastPut.body.country).toBe("Korea");
});

// Content rating loads as stored, reads Normal when unset, and the PUT sends
// the edited value.
it("loads the content rating and sends the edited one on save", async () => {
  vi.stubGlobal("scrollTo", vi.fn());
  const user = userEvent.setup();
  mount({ initialId: "p1" });
  const select = await screen.findByLabelText("Content rating");
  expect(select).toHaveValue("normal");

  await user.selectOptions(select, "unrestricted");
  await user.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(lastPut).not.toBeNull());
  expect(lastPut.body.content_rating).toBe("unrestricted");
});

// "Save" saves and fetches nothing; "Save & Replace" - the form's submit -
// then runs the publisher's autofill and shows what it wrote.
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
          <PublisherModifyTab initialId="p1" />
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
  const puts = () => fetch.mock.calls.filter(([, o]) => o?.method === "PUT");
  const autofills = () =>
    fetch.mock.calls.filter(([u, o]) => String(u).endsWith("/autofill") && o?.method === "POST");

  it("Save PUTs and asks for no autofill", async () => {
    vi.stubGlobal("scrollTo", vi.fn());
    withAutofill({});
    const user = userEvent.setup();
    mountWithToasts();
    await screen.findByDisplayValue("Bandai Namco");
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(screen.getByText("success: Publisher updated.")).toBeInTheDocument());
    expect(puts()).toHaveLength(1);
    expect(autofills()).toHaveLength(0);
  });

  it("Save & Replace is the form's submit and autofills after the save", async () => {
    vi.stubGlobal("scrollTo", vi.fn());
    withAutofill({ ...PUBLISHERS[0], website_url: "https://example.org", autofill_warnings: [] });
    const user = userEvent.setup();
    mountWithToasts();
    await screen.findByDisplayValue("Bandai Namco");
    const replace = screen.getByRole("button", { name: "Save & Replace" });
    expect(replace).toHaveAttribute("type", "submit");
    await user.click(replace);

    await waitFor(() => expect(autofills()).toHaveLength(1));
    expect(autofills()[0][0]).toBe("/api/publisher/p1/autofill");
    // The save came first.
    const order = fetch.mock.calls.map(([, o]) => o?.method);
    expect(order.indexOf("PUT")).toBeLessThan(order.lastIndexOf("POST"));
    expect(await screen.findByText("success: Publisher updated and autofilled.")).toBeInTheDocument();
    // The form takes what the autofill wrote.
    expect(screen.getByDisplayValue("https://example.org")).toBeInTheDocument();
  });

  it("Save & Replace names a failed source", async () => {
    vi.stubGlobal("scrollTo", vi.fn());
    withAutofill({ ...PUBLISHERS[0], autofill_warnings: ["IGDB: fetch failed (timeout)"] });
    const user = userEvent.setup();
    mountWithToasts();
    await screen.findByDisplayValue("Bandai Namco");
    await user.click(screen.getByRole("button", { name: "Save & Replace" }));

    expect(
      await screen.findByText("warning: Publisher saved, but: IGDB: fetch failed (timeout)"),
    ).toBeInTheDocument();
  });
});
