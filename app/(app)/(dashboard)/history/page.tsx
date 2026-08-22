import { PredictionHistoryTable } from "@/components/history/prediction-history-table";
import { PageHeader } from "@/components/layout/page-header";

export default function HistoryPage() {
  return (
    <>
      <PageHeader
        title="Farmer History"
        
      />
      <PredictionHistoryTable />
    </>
  );
}
