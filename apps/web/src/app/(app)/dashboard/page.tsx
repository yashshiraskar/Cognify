import { PlaceholderPage } from "@/components/shared/placeholder-page";

export default function DashboardPage() {
  return (
    <PlaceholderPage
      title="Dashboard"
      subtitle="Counts, running and recent analyses, daily usage, and quick start."
      phaseNote="Awaiting Phase 3 (/v1/analyses, /v1/analytics/summary) to display real user data. Prototype mock data is intentionally NOT wired here."
    />
  );
}

