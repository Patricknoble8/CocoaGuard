import { CHART_COLORS } from "@/lib/chart-colors";
import {
  fetchAccountStatistics,
  fetchDashboardAnalytics,
  fetchPredictions,
} from "@/services/predictions-api";
import type { DashboardAnalytics } from "@/types/dashboard";
import type { PredictionHistoryEntry } from "@/types/history";
import type { AccountStatistics } from "@/types/profile";
import type { DiseaseId } from "@/types/prediction";

const DAY_LABELS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"] as const;

function isHealthyEntry(entry: PredictionHistoryEntry): boolean {
  return entry.diseaseId === "healthy";
}

function countByDisease(
  predictions: PredictionHistoryEntry[],
): Map<DiseaseId | "healthy", number> {
  const counts = new Map<DiseaseId | "healthy", number>();
  for (const entry of predictions) {
    counts.set(entry.diseaseId, (counts.get(entry.diseaseId) ?? 0) + 1);
  }
  return counts;
}

function buildScanTrend(predictions: PredictionHistoryEntry[]) {
  const today = new Date();
  const days: { label: string; scans: number }[] = [];

  for (let offset = 6; offset >= 0; offset -= 1) {
    const date = new Date(today);
    date.setHours(0, 0, 0, 0);
    date.setDate(today.getDate() - offset);
    const next = new Date(date);
    next.setDate(date.getDate() + 1);

    const scans = predictions.filter((entry) => {
      const created = new Date(entry.date);
      return created >= date && created < next;
    }).length;

    days.push({
      label: DAY_LABELS[date.getDay()],
      scans,
    });
  }

  return days;
}

export function computeAccountStatistics(
  predictions: PredictionHistoryEntry[],
): AccountStatistics {
  const healthyLeaves = predictions.filter(isHealthyEntry).length;
  const diseasesDetected = predictions.length - healthyLeaves;
  const sorted = [...predictions].sort(
    (a, b) => new Date(b.date).getTime() - new Date(a.date).getTime(),
  );

  return {
    totalScans: predictions.length,
    healthyLeaves,
    diseasesDetected,
    lastScanDate: sorted[0]?.date ?? null,
  };
}

export function computeDashboardAnalytics(
  predictions: PredictionHistoryEntry[],
): DashboardAnalytics {
  const healthyCount = predictions.filter(isHealthyEntry).length;
  const diseasedCount = predictions.length - healthyCount;
  const counts = countByDisease(predictions);

  let mostCommonDisease = { name: "—", count: 0, sharePercent: 0 };
  for (const [id, count] of counts.entries()) {
    if (id === "healthy") continue;
    if (count > mostCommonDisease.count) {
      mostCommonDisease = {
        name: formatDiseaseLabel(id),
        count,
        sharePercent:
          diseasedCount > 0 ? Math.round((count / diseasedCount) * 100) : 0,
      };
    }
  }

  const diseaseCounts = [
    {
      disease: "CSSVD",
      count: counts.get("cssvd") ?? 0,
      fill: CHART_COLORS.cssvd,
    },
    {
      disease: "Anthracnose",
      count: counts.get("anthracnose") ?? 0,
      fill: CHART_COLORS.anthracnose,
    },
    {
      disease: "Healthy",
      count: counts.get("healthy") ?? 0,
      fill: CHART_COLORS.healthy,
    },
  ];

  const healthRatio =
    predictions.length === 0
      ? [
          { name: "Healthy", value: 0, fill: CHART_COLORS.healthy },
          { name: "Diseased", value: 0, fill: CHART_COLORS.diseased },
        ]
      : [
          { name: "Healthy", value: healthyCount, fill: CHART_COLORS.healthy },
          { name: "Diseased", value: diseasedCount, fill: CHART_COLORS.diseased },
        ];

  const recentActivity = [...predictions]
    .sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime())
    .slice(0, 5);

  return {
    summary: {
      totalScans: predictions.length,
      healthyCount,
      diseasedCount,
      mostCommonDisease,
    },
    healthRatio,
    diseaseCounts,
    scanTrend: buildScanTrend(predictions),
    recentActivity,
  };
}

export async function loadAccountStatistics(): Promise<AccountStatistics> {
  try {
    return await fetchAccountStatistics();
  } catch {
    const predictions = await fetchPredictions();
    return computeAccountStatistics(predictions);
  }
}

export async function loadDashboardAnalytics(): Promise<DashboardAnalytics> {
  try {
    return await fetchDashboardAnalytics();
  } catch {
    const predictions = await fetchPredictions();
    return computeDashboardAnalytics(predictions);
  }
}

function formatDiseaseLabel(id: DiseaseId): string {
  const labels: Record<DiseaseId, string> = {
    cssvd: "CSSVD",
    anthracnose: "Anthracnose Leaf",
    healthy: "Healthy Leaf",
  };
  return labels[id];
}
