// Moving a tag value from the Modify page: the targets are the server's, a
// pick previews and writes nothing, and only Move moves.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import OptionMove, { moveLines } from "./OptionMove";

const OPTION = {
  system_id: "o1",
  category: "Label",
  value: "治癒",
  move_targets: ["Genre Main", "Genre Sub"],
};
const MOVED = { ...OPTION, system_id: "o2", category: "Genre Main" };
const ANSWER = {
  option: MOVED,
  merged: true,
  stays: true,
  entries: 1,
  entries_staying: 3,
  aliases_lost: [{ source: "igdb", value: "Life", media_types: [] }],
};

let sent;
let answer;
beforeEach(() => {
  sent = [];
  answer = { ok: true, status: 200, json: async () => ANSWER };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url, options) => {
      sent.push([url, JSON.parse(options.body)]);
      return answer;
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

const pick = (category) =>
  userEvent.selectOptions(screen.getByLabelText("Move to category"), category);

it("previews on a pick and moves only on Move", async () => {
  const onMoved = vi.fn();
  render(<OptionMove option={OPTION} onMoved={onMoved} />);
  await pick("Genre Main");

  expect(
    await screen.findByText("1 media entry tagged 治癒 moves from Label to Genre Main."),
  ).toBeInTheDocument();
  expect(sent).toEqual([
    ["/api/options/o1/move", { category: "Genre Main", preview: true }],
  ]);
  expect(onMoved).not.toHaveBeenCalled();

  await userEvent.click(screen.getByRole("button", { name: "Move" }));
  expect(sent[1]).toEqual(["/api/options/o1/move", { category: "Genre Main", preview: false }]);
  expect(onMoved).toHaveBeenCalledWith(MOVED);
});

it("shows a refusal and offers no Move", async () => {
  answer = { ok: false, status: 422, json: async () => ({ detail: "It cannot move." }) };
  render(<OptionMove option={OPTION} onMoved={vi.fn()} />);
  await pick("Genre Sub");
  expect(await screen.findByRole("alert")).toHaveTextContent("It cannot move.");
  expect(screen.queryByRole("button", { name: "Move" })).not.toBeInTheDocument();
});

it("draws nothing for a value that does not move", () => {
  const { container } = render(
    <OptionMove option={{ ...OPTION, move_targets: [] }} onMoved={vi.fn()} />,
  );
  expect(container).toBeEmptyDOMElement();
});

it("says what merges, what stays and which aliases go, only when they do", () => {
  expect(moveLines(ANSWER, "治癒", "Label", "Genre Main")).toEqual([
    "1 media entry tagged 治癒 moves from Label to Genre Main.",
    "Genre Main already has 治癒: the two merge.",
    "治癒 stays in Label for 3 media entries.",
    'Alias dropped, Genre Main does not take it: igdb "Life" (every type).',
  ]);
  const plain = { ...ANSWER, merged: false, stays: false, entries: 0, aliases_lost: [] };
  expect(moveLines(plain, "治癒", "Label", "Genre Main")).toEqual([
    "0 media entries tagged 治癒 move from Label to Genre Main.",
  ]);
});
