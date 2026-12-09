// Frontend: data hooks for an entry's cast (character/person/role rows).
import { useQuery } from "@tanstack/react-query";
import { endpoints } from "../api/endpoints";
import { fetchJson } from "./queryUtils";

export function castingQueryKey(mediaType, entryId) {
  return ["casting", mediaType, String(entryId)];
}

export function useCasting(mediaType, entryId, options = {}) {
  const {
    enabled = true,
    staleTime = 30_000,
    queryOptions = {},
  } = options;

  return useQuery({
    queryKey: castingQueryKey(mediaType, entryId),
    queryFn: () => fetchJson(endpoints.casting.get(mediaType, entryId)),
    staleTime,
    enabled: enabled && !!mediaType && !!entryId,
    ...queryOptions,
  });
}

