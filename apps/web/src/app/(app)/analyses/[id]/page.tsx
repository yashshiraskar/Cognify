import { PlaceholderPage } from "@/components/shared/placeholder-page";

export default async function AnalysisDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <PlaceholderPage
      title={`Analysis ${id}`}
      subtitle="Live SSE pipeline timeline while running; full verified report when completed."
      phaseNote="Awaiting Phase 4 SSE stream (/v1/analyses/{id}/events) and Phase 5 report components matching the approved prototype."
    />
  );
}

