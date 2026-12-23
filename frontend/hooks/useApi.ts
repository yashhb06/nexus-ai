"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";

interface State<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
}

export function useApi<T>(path: string) {
  const [state, setState] = useState<State<T>>({ data: null, error: null, loading: true });
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let current = true;
    api<T>(path).then(
      (data) => current && setState({ data, error: null, loading: false }),
      (error: Error) =>
        current && setState((s) => ({ ...s, error: error.message, loading: false })),
    );
    return () => {
      current = false;
    };
  }, [path, version]);

  const reload = useCallback(() => {
    setState((s) => ({ ...s, error: null, loading: true }));
    setVersion((v) => v + 1);
  }, []);

  return { ...state, reload };
}
