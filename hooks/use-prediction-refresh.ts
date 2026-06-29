"use client";

import { useEffect, useState } from "react";

/** Re-render when prediction history changes in local storage. */
export function usePredictionRefresh(): number {
  const [version, setVersion] = useState(0);

  useEffect(() => {
    const handler = () => setVersion((current) => current + 1);
    window.addEventListener("predictions-updated", handler);
    return () => window.removeEventListener("predictions-updated", handler);
  }, []);

  return version;
}
