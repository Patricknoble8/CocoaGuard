import { PageHeader } from "@/components/layout/page-header";
import { UploadAnalyzer } from "@/components/upload/upload-analyzer";
import { MODEL_TRAINING_DATASET } from "@/lib/constants";

export default function UploadPage() {
  return (
    <>
      <PageHeader
        title="Upload cocoa leaf"
        description={`Capture or upload a farmer's cocoa leaf photo for CNN analysis trained from the ${MODEL_TRAINING_DATASET}.`}
      />
      <UploadAnalyzer />
    </>
  );
}
