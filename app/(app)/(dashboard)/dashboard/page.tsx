import { AnalyticsDashboard } from "@/components/dashboard/analytics-dashboard";
import { PageHeader } from "@/components/layout/page-header";

export default function DashboardPage() {
  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Farm health trends from saved cocoa leaf scans, disease counts, and recent field activity."
      />
      <AnalyticsDashboard />
    </>
  );
}
