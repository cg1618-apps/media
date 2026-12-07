import {
  autofillAfterAdd,
  enrichEntry,
  runAutofill,
  runEntityAutofill,
  showEnrichToast,
  showEntityAddToast,
  showEntitySaveToast,
} from "./enrich";

function response(ok, body, status = ok ? 200 : 500) {
  return Promise.resolve({ ok, status, json: () => Promise.resolve(body) });
}

afterEach(() => vi.unstubAllGlobals());

describe("enrichEntry", () => {
  it("returns the re-read entry when Replace succeeds", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() =>
        response(true, { status: "success", message: "Successfully updated A." }),
      )
      .mockImplementationOnce(() => response(true, { system_id: "a1", mal_rating: "8.7" }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(enrichEntry("anime", "a1")).resolves.toEqual({
      entry: { system_id: "a1", mal_rating: "8.7" },
      status: "success",
      message: "Successfully updated A.",
    });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/data-control/replace/anime/a1");
    expect(fetchMock.mock.calls[0][1].method).toBe("POST");
    expect(fetchMock.mock.calls[1][0]).toBe("/api/anime/a1");
  });

  it("passes a warning through with the server's message and still re-reads", async () => {
    const message = "A saved, but: MAL: fetch failed (timeout)";
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() =>
        response(true, {
          status: "warning",
          message,
          warnings: ["MAL: fetch failed (timeout)"],
        }),
      )
      .mockImplementationOnce(() => response(true, { system_id: "a1" }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(enrichEntry("anime", "a1")).resolves.toEqual({
      entry: { system_id: "a1" },
      status: "warning",
      message,
      warnings: ["MAL: fetch failed (timeout)"],
    });
  });

  it("is an error with the server's detail on a non-2xx, and re-reads nothing", async () => {
    const fetchMock = vi.fn(() => response(false, { detail: "Movie entry not found." }, 404));
    vi.stubGlobal("fetch", fetchMock);

    await expect(enrichEntry("movie", "m1")).resolves.toEqual({
      entry: null,
      status: "error",
      message: "Movie entry not found.",
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("names the status when a non-2xx carries no text detail", async () => {
    vi.stubGlobal("fetch", vi.fn(() => response(false, {}, 500)));
    await expect(enrichEntry("movie", "m1")).resolves.toMatchObject({
      status: "error",
      message: "HTTP 500",
    });
  });

  it("is an error when the re-read fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockImplementationOnce(() => response(true, { status: "success" }))
        .mockImplementationOnce(() => response(false, {}, 404)),
    );
    await expect(enrichEntry("book", "b1")).resolves.toEqual({
      entry: null,
      status: "error",
      message: "the entry could not be re-read",
    });
  });

  it("is an error when the network throws", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("offline"))));
    await expect(enrichEntry("manga", "g1")).resolves.toEqual({
      entry: null,
      status: "error",
      message: "network error",
    });
  });
});

describe("runAutofill", () => {
  it("reads a 200 without a status as success", async () => {
    vi.stubGlobal("fetch", vi.fn(() => response(true, {})));
    await expect(runAutofill("comic", "k1")).resolves.toEqual({
      status: "success",
      message: undefined,
    });
  });
});

describe("showEnrichToast", () => {
  it("is green with the caller's text on success", () => {
    const showToast = vi.fn();
    showEnrichToast(showToast, { status: "success", message: "x" }, "Entry appended.");
    expect(showToast).toHaveBeenCalledWith("success", "Entry appended.");
  });

  it("is yellow with the server's message on a warning", () => {
    const showToast = vi.fn();
    showEnrichToast(
      showToast,
      { status: "warning", message: "K saved, but: Comic Vine: hourly budget spent; try again later" },
      "Entry appended.",
    );
    expect(showToast).toHaveBeenCalledWith(
      "warning",
      "K saved, but: Comic Vine: hourly budget spent; try again later",
    );
  });

  it("is yellow and says the save stands on an error", () => {
    const showToast = vi.fn();
    showEnrichToast(showToast, { status: "error", message: "HTTP 500" }, "Entry appended.");
    expect(showToast).toHaveBeenCalledWith(
      "warning",
      "Saved, but autofill failed: HTTP 500 - run Autofill later.",
    );
  });
});

describe("runEntityAutofill", () => {
  it("is a success when no source warned", async () => {
    vi.stubGlobal("fetch", vi.fn(() => response(true, { system_id: "p1", autofill_warnings: [] })));
    const result = await runEntityAutofill("person", "p1");
    expect(result.status).toBe("success");
    expect(result.entity.system_id).toBe("p1");
    expect(fetch.mock.calls[0][0]).toBe("/api/person/p1/autofill");
  });

  it("is a warning naming each failed source, with the entity", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        response(true, {
          system_id: "p1",
          autofill_warnings: ["MAL: fetch failed (no such record)", "TMDB: fetch failed (x)"],
        }),
      ),
    );
    const result = await runEntityAutofill("person", "p1");
    expect(result).toMatchObject({
      status: "warning",
      message: "MAL: fetch failed (no such record); TMDB: fetch failed (x)",
    });
    expect(result.entity.system_id).toBe("p1");
  });

  it("is an error with the server's detail, and no entity", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => response(false, { detail: "This person has no MAL or IMDb link." }, 422)),
    );
    await expect(runEntityAutofill("person", "p1")).resolves.toEqual({
      entity: null,
      status: "error",
      message: "This person has no MAL or IMDb link.",
    });
  });
});

describe("autofillAfterAdd", () => {
  it("fetches nothing for a record with no source link", async () => {
    vi.stubGlobal("fetch", vi.fn());
    await expect(autofillAfterAdd("person", { system_id: "p1", mal_id: null })).resolves.toBeNull();
    await expect(autofillAfterAdd("publisher", { system_id: "b1" })).resolves.toBeNull();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("runs the entity's Autofill when it has one", async () => {
    vi.stubGlobal("fetch", vi.fn(() => response(true, { system_id: "s1", autofill_warnings: [] })));
    const result = await autofillAfterAdd("studio", { system_id: "s1", igdb_id: 70 });
    expect(result.status).toBe("success");
    expect(fetch.mock.calls[0][0]).toBe("/api/studio/s1/autofill");
  });

  it("runs a publisher's Autofill on an IGDB page link, whose id the server looks up", async () => {
    vi.stubGlobal("fetch", vi.fn(() => response(true, { system_id: "b1", autofill_warnings: [] })));
    const result = await autofillAfterAdd("publisher", {
      system_id: "b1",
      igdb_id: null,
      igdb_link: "https://www.igdb.com/companies/fromsoftware",
    });
    expect(result.status).toBe("success");
    expect(fetch.mock.calls[0][0]).toBe("/api/publisher/b1/autofill");
  });
});

describe("the entity toasts", () => {
  it("say an Autofill failure in the media entry wording, on Add and Modify", () => {
    const showToast = vi.fn();
    const failed = { status: "error", message: "HTTP 500" };
    showEntityAddToast(showToast, "Studio", failed);
    showEntitySaveToast(showToast, "Person", failed);
    expect(showToast.mock.calls).toEqual([
      ["warning", "Saved, but autofill failed: HTTP 500 - run Autofill later."],
      ["warning", "Saved, but autofill failed: HTTP 500 - run Autofill later."],
    ]);
  });

  it("is green on Add when nothing ran or everything went through", () => {
    const showToast = vi.fn();
    showEntityAddToast(showToast, "Character", null);
    showEntityAddToast(showToast, "Character", { status: "success" });
    expect(showToast.mock.calls).toEqual([
      ["success", "Character appended successfully."],
      ["success", "Character appended successfully."],
    ]);
  });
});
