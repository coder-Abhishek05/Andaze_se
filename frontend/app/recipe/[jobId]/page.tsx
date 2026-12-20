import RecipePlayer from "@/components/RecipePlayer";

export default async function RecipePage({ params }: { params: Promise<{ jobId: string }> }) {
  const { jobId } = await params;
  return <RecipePlayer jobId={jobId} />;
}
