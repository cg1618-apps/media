// Frontend: the query and mutation hooks for the Alias Review page.
//
// The pending list is refetched after every action, which also invalidates
// the options lists - Map and New option add aliases, scopes and options -
// and tells the nav badge to read its count again
// (announceAliasReviewChanged, hooks/useNavBadges.js).
//
// Every route asks manage.options, as App.jsx's /alias-review route does.
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { fetchJson, jsonBody } from "../client";
import { endpoints } from "../endpoints";
import { useApiQuery } from "../../hooks/useApiQuery";
import { announceAliasReviewChanged } from "../../hooks/useNavBadges";

export const ALIAS_REVIEW_QUERY_KEY = ["alias-review"];

/** Every pending value: `[{ source, kind, value, entry_count, entries, ... }]`. */
export function useAliasPending({ enabled = true } = {}) {
  return useApiQuery([...ALIAS_REVIEW_QUERY_KEY, "pending"], endpoints.aliases.pending(), {
    enabled,
  });
}

/**
 * One review action. `mutate({ ...body, preview: true })` returns what it
 * would change and writes nothing; without `preview` it writes and the
 * review lists and options are refetched.
 */
function useAliasAction(url) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body) => fetchJson(url, { method: "POST", ...jsonBody(body) }),
    onSuccess: (_data, body) => {
      if (body?.preview) return;
      queryClient.invalidateQueries({ queryKey: ALIAS_REVIEW_QUERY_KEY });
      queryClient.invalidateQueries({ queryKey: ["options"] });
      announceAliasReviewChanged();
    },
  });
}

export const useMapAlias = () => useAliasAction(endpoints.aliases.map());
export const useNewOptionAlias = () => useAliasAction(endpoints.aliases.newOption());
export const useBlockAlias = () => useAliasAction(endpoints.aliases.block());
