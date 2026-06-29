"use client";

import { useEffect, useState } from "react";
import { Calendar, Leaf, Scan, ShieldAlert } from "lucide-react";

import { useAuth } from "@/hooks/use-auth";
import { usePredictionRefresh } from "@/hooks/use-prediction-refresh";
import { loadAccountStatistics } from "@/services/analytics";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { AccountStatistics } from "@/types/profile";

const dateFormatter = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
});

export function AccountStatsCards() {
  const { user } = useAuth();
  const refreshVersion = usePredictionRefresh();
  const [stats, setStats] = useState<AccountStatistics | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    if (!user) {
      return;
    }

    let cancelled = false;

    async function load() {
      setIsLoading(true);
      try {
        const data = await loadAccountStatistics();
        if (!cancelled) {
          setStats(data);
        }
      } catch {
        if (!cancelled) {
          setStats(null);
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

  if (!user || isLoading || !stats) {
    return null;
  }

  const items = [
    {
      title: "Total scans",
      value: stats.totalScans,
      icon: Scan,
    },
    {
      title: "Healthy leaves scanned",
      value: stats.healthyLeaves,
      icon: Leaf,
    },
    {
      title: "Diseases detected",
      value: stats.diseasesDetected,
      icon: ShieldAlert,
    },
    {
      title: "Last scan date",
      value: stats.lastScanDate
        ? dateFormatter.format(new Date(stats.lastScanDate))
        : "—",
      icon: Calendar,
    },
  ] as const;

  return (
    <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {items.map(({ title, value, icon: Icon }) => (
        <li key={title}>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                {title}
              </CardTitle>
              <Icon className="size-4 text-primary" aria-hidden />
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-semibold tabular-nums">{value}</p>
            </CardContent>
          </Card>
        </li>
      ))}
    </ul>
  );
}
