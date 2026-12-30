import { AnalysisDetailView } from "@/features/analysis/analysis-detail-view";

export default async function AnalysisDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <AnalysisDetailView analysisId={id} />;
}

