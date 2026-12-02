// The duplicates view: every cluster kind the backend returns has a tab, and
// each of its three shapes renders from the keys the backend actually sends.
import { fireEvent, render, screen } from "@testing-library/react";

import DuplicatesView, { countDuplicates } from "./DuplicatesView";

let auth = { visibleGatedTypes: [] };
vi.mock("../../contexts/AuthContext", () => ({ useAuth: () => auth }));

const results = {
  franchise: [],
  comic: [
    [
      { system_id: "c1aaaaaaaa", franchise_id: "f1", comic_name_en: "Avengers" },
      { system_id: "c2aaaaaaaa", franchise_id: "f1", comic_name_en: "avengers" },
    ],
  ],
  game: [[{ system_id: "g1" }, { system_id: "g2" }]],
  h_game: [[{ system_id: "x1" }, { system_id: "x2" }]],
  system_options: [
    [
      { id: "o1aaaaaaaa", category: "Platform", option_value: "Netflix" },
      { id: "o2aaaaaaaa", category: "Platform", option_value: "netflix" },
    ],
  ],
  entities: [
    { kind: "person", key: "kana", ids: ["p1aaaaaaaa", "p2aaaaaaaa"], names: ["Kana", "KANA"] },
  ],
};

beforeEach(() => {
  auth = { visibleGatedTypes: [] };
});

it("draws comic, game and the entity tab, and hides the gated ones", () => {
  render(<DuplicatesView results={results} />);
  expect(screen.getByRole("tab", { name: /^Comic/ })).toBeInTheDocument();
  expect(screen.getByRole("tab", { name: /^Game/ })).toBeInTheDocument();
  expect(screen.getByRole("tab", { name: /People & Companies/ })).toBeInTheDocument();
  expect(screen.queryByRole("tab", { name: /H-Game/ })).not.toBeInTheDocument();
  expect(countDuplicates(results, auth)).toBe(4);
});

it("draws a gated tab for a session that may see the type", () => {
  auth = { visibleGatedTypes: ["h-game"] };
  render(<DuplicatesView results={results} />);
  expect(screen.getByRole("tab", { name: /H-Game/ })).toBeInTheDocument();
  expect(countDuplicates(results, auth)).toBe(5);
});

it("renders a system option by its id and option_value", () => {
  render(<DuplicatesView results={results} />);
  fireEvent.click(screen.getByRole("tab", { name: /Sys\. Options/ }));
  expect(screen.getByText("[o1aaaaaa…] Netflix")).toBeInTheDocument();
  expect(screen.getByText("[o2aaaaaa…] netflix")).toBeInTheDocument();
});

it("renders an entity cluster's names", () => {
  render(<DuplicatesView results={results} />);
  fireEvent.click(screen.getByRole("tab", { name: /People & Companies/ }));
  expect(screen.getByText("person")).toBeInTheDocument();
  expect(screen.getByText("KANA")).toBeInTheDocument();
});

it("draws collection and character clusters by their names", () => {
  const more = {
    collection: [
      [
        { system_id: "k1aaaaaaaa", collection_name_en: "Gundam" },
        { system_id: "k2aaaaaaaa", collection_name_alt: "gundam, 鋼彈" },
      ],
    ],
    character: [
      [
        { system_id: "h1aaaaaaaa", name_en: "Fern" },
        { system_id: "h2aaaaaaaa", name_cn: "菲倫", name_alt: "fern" },
      ],
    ],
  };
  render(<DuplicatesView results={more} />);
  fireEvent.click(screen.getByRole("tab", { name: /^Collection/ }));
  expect(screen.getByText("Gundam")).toBeInTheDocument();
  expect(screen.getByText("gundam, 鋼彈")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("tab", { name: /^Character/ }));
  expect(screen.getByText("Fern")).toBeInTheDocument();
  expect(screen.getByText("菲倫")).toBeInTheDocument();
});

it("draws the new key columns, and a blank franchise as none", () => {
  const book = {
    book: [
      [
        { system_id: "b1aaaaaaaa", franchise_id: null, region: "JP", type: "輕小說", version: "Original", book_name_en: "Dune" },
        { system_id: "b2aaaaaaaa", franchise_id: null, region: "JP", type: "輕小說", version: "Original", book_name_en: "dune" },
      ],
    ],
  };
  render(<DuplicatesView results={book} />);
  fireEvent.click(screen.getByRole("tab", { name: /^Book/ }));
  expect(screen.getByText("Franchise: —")).toBeInTheDocument();
  expect(screen.getByText("Region: JP")).toBeInTheDocument();
  expect(screen.getByText("Type: 輕小說")).toBeInTheDocument();
  expect(screen.getByText("Version: Original")).toBeInTheDocument();
});
