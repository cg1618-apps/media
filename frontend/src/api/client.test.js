import { afterEach, describe, expect, it, vi } from "vitest";

import { errorMessage, fetchJson } from "./client";

describe("errorMessage", () => {
  it("reads an HTTPException's string detail", () => {
    expect(errorMessage({ detail: "Option already exists." }, "x")).toBe(
      "Option already exists.",
    );
  });

  it("reads a validation error's messages without pydantic's prefix", () => {
    expect(
      errorMessage(
        { detail: [{ msg: "Value error, Keep one." }, { msg: "Field required" }] },
        "x",
      ),
    ).toBe("Keep one. Field required");
  });

  it("falls back when the body says nothing", () => {
    expect(errorMessage(null, "Request failed")).toBe("Request failed");
    expect(errorMessage({ detail: [] }, "Request failed")).toBe("Request failed");
  });
});

describe("fetchJson", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("throws the server's message with the response status", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 409,
        statusText: "Conflict",
        json: async () => ({ detail: "A pull is running." }),
      })),
    );

    await expect(fetchJson("/x")).rejects.toMatchObject({
      message: "A pull is running.",
      status: 409,
    });
  });
});
