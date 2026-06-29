import type { PredictionHistoryEntry } from "@/types/history";

export type DashboardSummary = {
  totalScans: number;
  healthyCount: number;
  diseasedCount: number;
  mostCommonDisease: {
    name: string;
    count: number;
    sharePercent: number;
  };
};

export type HealthRatioDatum = {
  name: string;
  value: number;
  fill: string;
};

export type DiseaseCountDatum = {
  disease: string;
  count: number;
  fill: string;
};

export type ScanTrendDatum = {
  label: string;
  scans: number;
};

export type DashboardAnalytics = {
  summary: DashboardSummary;
  healthRatio: HealthRatioDatum[];
  diseaseCounts: DiseaseCountDatum[];
  scanTrend: ScanTrendDatum[];
  recentActivity: PredictionHistoryEntry[];
};
