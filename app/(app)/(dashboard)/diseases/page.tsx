import { DiseaseKnowledgeBase } from "@/components/diseases/disease-knowledge-base";
import { DiseaseOverviewCards } from "@/components/diseases/disease-overview-cards";
import { PageHeader } from "@/components/layout/page-header";

export default function DiseasesPage() {
  return (
    <>
      <PageHeader
        title="Disease Library"
        description="Field reference for cocoa leaf conditions detected by CocoaGuard—symptoms, causes, prevention, and treatment."
      />
      <DiseaseOverviewCards />
      <DiseaseKnowledgeBase />
    </>
  );
}
