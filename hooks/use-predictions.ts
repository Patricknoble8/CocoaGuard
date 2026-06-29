"use client";

import { useEffect, useState } from "react";

import { useAuth } from "@/hooks/use-auth";
import { usePredictionRefresh } from "@/hooks/use-prediction-refresh";
import { fetchPredictions } from "@/services/predictions-api";
import type { PredictionHistoryEntry } from "@/types/history";

const EMPTY_PREDICTIONS: PredictionHistoryEntry[] = [];

export function usePredictions() {
  const { isAuthenticated } = useAuth();
  const refreshVersion = usePredictionRefresh();
  const [predictions, setPredictions] = useState<PredictionHistoryEntry[]>(
    EMPTY_PREDICTIONS,
  );
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated) {
      return;
    }

    let cancelled = false;

    async function load() {
      setIsLoading(true);
      try {
        const data = await fetchPredictions();
        if (!cancelled) {
          setPredictions(data);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setPredictions([]);
          setError(
            err instanceof Error ? err.message : "Failed to load predictions.",
          );
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }

    void load();

    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, refreshVersion]);

  return {
    predictions: isAuthenticated ? predictions : EMPTY_PREDICTIONS,
    isLoading: isAuthenticated ? isLoading : false,
    error: isAuthenticated ? error : null,
  };
}
