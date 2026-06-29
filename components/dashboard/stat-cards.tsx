import { Activity, Leaf, Scan, TrendingUp } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { DashboardSummary } from "@/types/dashboard";

type StatCardsProps = {
  summary: DashboardSummary;
  weeklyScans: number;
};

export function StatCards({ summary, weeklyScans }: StatCardsProps) {
  const healthyPercent = Math.round(
    (summary.healthyCount / summary.totalScans) * 100,
  );
  const diseasedPercent = 100 - healthyPercent;

  return (
    <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <li>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Total scans
            </CardTitle>
            <Scan className="size-4 text-primary" aria-hidden />
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-semibold tabular-nums">
              {summary.totalScans}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              All-time leaf analyses
            </p>
          </CardContent>
        </Card>
      </li>
      <li>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Healthy vs diseased
            </CardTitle>
            <Leaf className="size-4 text-primary" aria-hidden />
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-semibold tabular-nums">
              {healthyPercent}%{" "}
              <span className="text-lg font-normal text-muted-foreground">
                healthy
              </span>
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {summary.healthyCount} healthy · {summary.diseasedCount} diseased (
              {diseasedPercent}%)
            </p>
          </CardContent>
        </Card>
      </li>
      <li>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              Most common disease
            </CardTitle>
            <TrendingUp className="size-4 text-primary" aria-hidden />
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-semibold">
              {summary.mostCommonDisease.name}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {summary.mostCommonDisease.count} detections (
              {summary.mostCommonDisease.sharePercent}% of diseased scans)
            </p>
          </CardContent>
        </Card>
      </li>
      <li>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              This week
            </CardTitle>
            <Activity className="size-4 text-primary" aria-hidden />
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-semibold tabular-nums">{weeklyScans}</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Last 7 days
            </p>
          </CardContent>
        </Card>
      </li>
    </ul>
  );
}
