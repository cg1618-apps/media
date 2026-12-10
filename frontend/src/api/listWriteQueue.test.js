// Personal list writes for one media entry run one at a time, in the order
// they were queued; writes for different entries do not wait for each other.
import { describe, expect, it } from "vitest";

import { enqueueListWrite, hasNewerListWrite } from "./listWriteQueue";

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

const flush = () => new Promise((resolve) => setTimeout(resolve, 0));

describe("enqueueListWrite", () => {
  it("starts a media entry's second write only once the first has settled", async () => {
    const first = deferred();
    const second = deferred();
    const started = [];
    const one = enqueueListWrite("q1", () => {
      started.push("first");
      return first.promise;
    });
    const two = enqueueListWrite("q1", () => {
      started.push("second");
      return second.promise;
    });
    await flush();
    expect(started).toEqual(["first"]);

    first.resolve(1);
    await expect(one).resolves.toBe(1);
    await flush();
    expect(started).toEqual(["first", "second"]);

    second.resolve(2);
    await expect(two).resolves.toBe(2);
  });

  it("runs the next write after a failed one", async () => {
    const first = deferred();
    const one = enqueueListWrite("q2", () => first.promise);
    const two = enqueueListWrite("q2", () => Promise.resolve("saved"));
    first.reject(new Error("offline"));
    await expect(one).rejects.toThrow("offline");
    await expect(two).resolves.toBe("saved");
  });

  it("does not hold one media entry's write behind another's", async () => {
    const blocked = deferred();
    enqueueListWrite("q3", () => blocked.promise);
    let otherStarted = false;
    const other = enqueueListWrite("q4", () => {
      otherStarted = true;
      return Promise.resolve("other");
    });
    await flush();
    expect(otherStarted).toBe(true);
    await expect(other).resolves.toBe("other");
    blocked.resolve();
  });
});

describe("hasNewerListWrite", () => {
  it("is true for a write settling while a later one waits, false for the last", async () => {
    const first = deferred();
    const second = deferred();
    const one = enqueueListWrite("q5", () => first.promise);
    const two = enqueueListWrite("q5", () => second.promise);

    first.resolve();
    await one;
    expect(hasNewerListWrite("q5")).toBe(true);

    second.resolve();
    await two;
    expect(hasNewerListWrite("q5")).toBe(false);
  });

  it("is false for a media entry with nothing queued", () => {
    expect(hasNewerListWrite("never-written")).toBe(false);
  });

  it("counts a failed write as settled", async () => {
    const one = enqueueListWrite("q6", () => Promise.reject(new Error("offline")));
    await expect(one).rejects.toThrow();
    expect(hasNewerListWrite("q6")).toBe(false);
  });
});
