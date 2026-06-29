import type { DiseaseId } from "@/types/prediction";

export type DiseaseStyle = {
  label: string;
  badgeClassName: string;
  progressClassName: string;
  ringClassName: string;
};

export const diseaseStyles: Record<DiseaseId, DiseaseStyle> = {
  cssvd: {
    label: "CSSVD",
    badgeClassName:
      "border-amber-300/80 bg-amber-100 text-amber-950 dark:bg-amber-950/40 dark:text-amber-100",
    progressClassName: "bg-amber-600",
    ringClassName: "ring-amber-500/30",
  },
  anthracnose: {
    label: "Anthracnose Leaf",
    badgeClassName:
      "border-red-300/80 bg-red-100 text-red-950 dark:bg-red-950/40 dark:text-red-100",
    progressClassName: "bg-red-600",
    ringClassName: "ring-red-500/30",
  },
  healthy: {
    label: "Healthy Leaf",
    badgeClassName:
      "border-emerald-300/80 bg-emerald-100 text-emerald-950 dark:bg-emerald-950/40 dark:text-emerald-100",
    progressClassName: "bg-emerald-600",
    ringClassName: "ring-emerald-500/30",
  },
};

export function getDiseaseStyle(diseaseId: DiseaseId): DiseaseStyle {
  return diseaseStyles[diseaseId];
}
