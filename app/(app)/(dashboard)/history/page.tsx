import { PredictionHistoryTable } from "@/components/history/prediction-history-table";
import { PageHeader } from "@/components/layout/page-header";

export default function HistoryPage() {
  return (
    <>
      <PageHeader
        title="Farmer History"
        description="Review saved cocoa leaf results, detected diseases, CNN confidence scores, and treatment recommendations."
      />
      <PredictionHistoryTable />
    </>
  );
}
