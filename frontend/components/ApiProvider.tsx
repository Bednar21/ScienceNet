"use client";

import { createContext, useContext, useMemo, type ReactNode } from "react";

import { ApiClient } from "@/lib/api";

const ApiContext = createContext<ApiClient | null>(null);

export function ApiProvider({ base, children }: { base: string; children: ReactNode }) {
  const client = useMemo(() => new ApiClient(base), [base]);
  return <ApiContext.Provider value={client}>{children}</ApiContext.Provider>;
}

export function useApi(): ApiClient {
  const client = useContext(ApiContext);
  if (!client) throw new Error("useApi poza ApiProvider");
  return client;
}
