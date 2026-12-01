import { describe, expect, it } from "vitest";

import { errorMessage } from "./client";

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
