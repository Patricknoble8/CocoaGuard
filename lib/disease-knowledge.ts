import { getDiseaseStyle } from "@/lib/diseases";
import type {
  DiseaseKnowledgeEntry,
  KnowledgeDiseaseId,
} from "@/types/disease-knowledge";

const healthyStyle = {
  badgeClassName:
    "border-emerald-300/80 bg-emerald-100 text-emerald-950 dark:bg-emerald-950/40 dark:text-emerald-100",
};

export const diseaseKnowledgeEntries: DiseaseKnowledgeEntry[] = [
  {
    id: "cssvd",
    name: "CSSVD",
    summary:
      "Cocoa Swollen Shoot Virus Disease — a serious viral infection spread by mealybugs that can devastate yields.",
    badgeClassName: getDiseaseStyle("cssvd").badgeClassName,
    sections: [
      {
        title: "Symptoms",
        items: [
          "Reddish vein banding and chlorotic mottling on young leaves.",
          "Swollen stems and bunchy, stunted shoot growth.",
          "Gradual dieback of branches and reduced pod formation.",
        ],
      },
      {
        title: "Causes",
        items: [
          "Cacao swollen shoot virus transmitted chiefly by mealybugs (Planococcoides spp.).",
          "Movement of infected planting material between farms.",
          "Proximity to infected trees in neighboring plots.",
        ],
      },
      {
        title: "Prevention",
        items: [
          "Use certified virus-free seedlings from reputable nurseries.",
          "Control mealybug vectors with monitoring and targeted interventions.",
          "Remove and destroy suspect trees early; restrict tool sharing between blocks.",
        ],
      },
      {
        title: "Treatment",
        items: [
          "No cure exists — focus on removal of infected trees to limit spread.",
          "Replant with tolerant varieties where available, following extension guidance.",
          "Coordinate with local cocoa board / extension services for outbreak reporting.",
        ],
      },
    ],
  },
  {
    id: "anthracnose",
    name: "Anthracnose Leaf",
    summary:
      "Fungal leaf disease that can produce necrotic lesions and reduce canopy health in cocoa.",
    badgeClassName: getDiseaseStyle("anthracnose").badgeClassName,
    sections: [
      {
        title: "Symptoms",
        items: [
          "Brown to dark necrotic lesions on cocoa leaves.",
          "Irregular spots that may expand along leaf margins or veins.",
          "Premature leaf drop when infection pressure is high.",
        ],
      },
      {
        title: "Causes",
        items: [
          "Colletotrichum infection favored by humidity and wounded tissue.",
          "Dense canopy conditions that keep leaves wet for long periods.",
          "Spread through rain splash, infected debris, and contaminated tools.",
        ],
      },
      {
        title: "Prevention",
        items: [
          "Prune to improve airflow and reduce persistent leaf wetness.",
          "Remove infected debris from around cocoa trees.",
          "Sanitize tools between blocks and avoid unnecessary leaf injury.",
        ],
      },
      {
        title: "Treatment",
        items: [
          "Remove heavily infected leaves and destroy them away from plots.",
          "Use locally approved fungicide programs when disease pressure persists.",
          "Keep monitoring new leaf flushes after treatment.",
        ],
      },
    ],
  },
  {
    id: "healthy",
    name: "Healthy Leaf",
    summary:
      "No disease detected — leaves show normal color, texture, and growth for productive trees.",
    badgeClassName: healthyStyle.badgeClassName,
    sections: [
      {
        title: "Symptoms",
        items: [
          "Uniform green coloration without mottling, banding, or necrotic spots.",
          "Smooth leaf margins and typical vein pattern for the variety.",
          "Steady shoot extension and healthy pod set on mature trees.",
        ],
      },
      {
        title: "Causes",
        items: [
          "Balanced nutrition, adequate shade, and effective pest management.",
          "Absence of major pathogens and low vector pressure.",
          "Good farm hygiene and use of clean planting material.",
        ],
      },
      {
        title: "Prevention",
        items: [
          "Continue regular scouting to catch problems early.",
          "Maintain soil fertility and mulch based on soil tests.",
          "Record baseline photos to compare future scans.",
        ],
      },
      {
        title: "Treatment",
        items: [
          "No treatment required — maintain current good practices.",
          "Keep monitoring after weather extremes or pest outbreaks nearby.",
          "Re-scan if symptoms appear on new flushes.",
        ],
      },
    ],
  },
];

export function getDiseaseKnowledge(
  id: KnowledgeDiseaseId,
): DiseaseKnowledgeEntry | undefined {
  return diseaseKnowledgeEntries.find((entry) => entry.id === id);
}
