"use client";

import { useEffect, useState } from "react";

import { DashboardCharts } from "@/components/dashboard/dashboard-charts";
import { RecentActivity } from "@/components/dashboard/recent-activity";
import { StatCards } from "@/components/dashboard/stat-cards";
import { useAuth } from "@/hooks/use-auth";
import { usePredictionRefresh } from "@/hooks/use-prediction-refresh";
import { loadDashboardAnalytics } from "@/services/analytics";
import type { DashboardAnalytics } from "@/types/dashboard";

export function AnalyticsDashboard() {
  const { user } = useAuth();
  const refreshVersion = usePredictionRefresh();
  const [analytics, setAnalytics] = useState<DashboardAnalytics | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user) {
      return;
    }

    let cancelled = false;

    async function load() {
      setIsLoading(true);
      try {
        const data = await loadDashboardAnalytics();
        if (!cancelled) {
          setAnalytics(data);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setAnalytics(null);
          setError(
            err instanceof Error ? err.message : "Failed to load analytics.",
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
  }, [user, refreshVersion]);

  if (!user) {
    return (
      <div className="rounded-xl border border-dashed border-border bg-muted/20 p-12 text-center text-sm text-muted-foreground">
        Sign in to view your analytics dashboard.
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="rounded-xl border border-dashed border-border bg-muted/20 p-12 text-center text-sm text-muted-foreground">
        Loading analytics…
      </div>
    );
  }

  if (error || !analytics) {
    return (
      <div className="rounded-xl border border-dashed border-destructive/40 bg-destructive/5 p-12 text-center text-sm text-destructive">
        {error ?? "Failed to load analytics."}
      </div>
    );
  }

  const { summary, healthRatio, diseaseCounts, scanTrend, recentActivity } =
    analytics;
  const weeklyScans = scanTrend.reduce((sum, day) => sum + day.scans, 0);

  return (
    <div className="space-y-6">
      <StatCards summary={summary} weeklyScans={weeklyScans} />
      <DashboardCharts
        healthRatio={healthRatio}
        diseaseCounts={diseaseCounts}
        scanTrend={scanTrend}
      />
      <RecentActivity items={recentActivity} />
    </div>
  );
}
