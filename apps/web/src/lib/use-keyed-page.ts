"use client";

import { useState } from "react";

/**
 * Pagination state that resets to page 1 whenever ``key`` (e.g. the serialized filters) changes,
 * without a state-syncing effect: the stored page only applies to the key it was set for.
 */
export function useKeyedPage(key: string): [number, (page: number) => void] {
  const [state, setState] = useState({ key, page: 1 });
  const page = state.key === key ? state.page : 1;
  return [page, (next: number) => setState({ key, page: next })];
}
