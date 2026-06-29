import type { DiseaseId } from "@/types/prediction";

export type KnowledgeDiseaseId = DiseaseId | "healthy";

export type DiseaseKnowledgeSection = {
  title: "Symptoms" | "Causes" | "Prevention" | "Treatment";
  items: string[];
};

export type DiseaseKnowledgeEntry = {
  id: KnowledgeDiseaseId;
  name: string;
  summary: string;
  badgeClassName: string;
  sections: DiseaseKnowledgeSection[];
};
