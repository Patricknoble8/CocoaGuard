"use client";

import {
  AlertTriangle,
  CheckCircle2,
  ImageOff,
  Leaf,
  Loader2,
  MessageSquareText,
  Send,
} from "lucide-react";
import { useMemo, useState, type FormEvent } from "react";
import { toast } from "sonner";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { submitPredictionFeedback } from "@/services/predictions-api";
import type {
  PredictionFeedback,
  PredictionFeedbackActualLabel,
  PredictionFeedbackSummary,
  PredictionFeedbackType,
} from "@/types/feedback";
import type { DiseaseId } from "@/types/prediction";

type PredictionFeedbackPanelProps = {
  initialFeedback?: PredictionFeedbackSummary;
  predictionId?: string;
  predictedDiseaseId: DiseaseId;
};

const actualLabelOptions: {
  label: string;
  value: PredictionFeedbackActualLabel;
}[] = [
  { label: "CSSVD leaf", value: "cssvd" },
  { label: "Anthracnose leaf", value: "anthracnose" },
  { label: "Healthy leaf", value: "healthy" },
  { label: "Not cocoa leaf", value: "not_cocoa_leaf" },
  { label: "Poor-quality photo", value: "poor_quality" },
  { label: "Unknown", value: "unknown" },
];

const feedbackTypeLabels: Record<PredictionFeedbackType, string> = {
  correct: "Correct",
  wrong_prediction: "Wrong disease",
  not_cocoa_leaf: "Not cocoa leaf",
  poor_quality: "Poor photo",
  other: "Other",
};

function feedbackSummary(
  feedback: PredictionFeedback,
): PredictionFeedbackSummary {
  return {
    id: feedback.id,
    date: feedback.date,
    feedbackType: feedback.feedbackType,
    actualLabel: feedback.actualLabel,
    reviewStatus: feedback.reviewStatus,
  };
}

function defaultActualLabel(
  feedbackType: PredictionFeedbackType,
  predictedDiseaseId: DiseaseId,
): PredictionFeedbackActualLabel {
  if (feedbackType === "correct") return predictedDiseaseId;
  if (feedbackType === "not_cocoa_leaf") return "not_cocoa_leaf";
  if (feedbackType === "poor_quality") return "poor_quality";
  return "unknown";
}

function actualLabelText(label?: PredictionFeedbackActualLabel | null): string {
  return (
    actualLabelOptions.find((option) => option.value === label)?.label ??
    "Not specified"
  );
}

export function PredictionFeedbackPanel({
  initialFeedback,
  predictionId,
  predictedDiseaseId,
}: PredictionFeedbackPanelProps) {
  const [submittedFeedback, setSubmittedFeedback] =
    useState<PredictionFeedbackSummary | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [draftFeedbackType, setDraftFeedbackType] =
    useState<PredictionFeedbackType>("wrong_prediction");
  const [actualLabel, setActualLabel] =
    useState<PredictionFeedbackActualLabel>("unknown");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submittingType, setSubmittingType] =
    useState<PredictionFeedbackType | null>(null);

  const feedback = submittedFeedback ?? initialFeedback ?? null;
  const isSubmitting = submittingType !== null;

  const dialogTitle = useMemo(
    () => feedbackTypeLabels[draftFeedbackType],
    [draftFeedbackType],
  );

  async function submitFeedback(
    feedbackType: PredictionFeedbackType,
    nextActualLabel: PredictionFeedbackActualLabel | null,
    nextNotes?: string | null,
  ) {
    if (!predictionId) {
      toast.error("Save the prediction before sending feedback.");
      return;
    }

    setSubmittingType(feedbackType);
    setError(null);

    try {
      const response = await submitPredictionFeedback(predictionId, {
        feedbackType,
        actualLabel: nextActualLabel,
        notes: nextNotes?.trim() || null,
      });
      setSubmittedFeedback(feedbackSummary(response));
      setDialogOpen(false);
      toast.success("Feedback queued for dataset review.");
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Could not submit feedback.";
      setError(message);
      toast.error(message);
    } finally {
      setSubmittingType(null);
    }
  }

  function openDetailedFeedback(feedbackType: PredictionFeedbackType) {
    setDraftFeedbackType(feedbackType);
    setActualLabel(defaultActualLabel(feedbackType, predictedDiseaseId));
    setNotes("");
    setError(null);
    setDialogOpen(true);
  }

  function handleDetailedSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitFeedback(draftFeedbackType, actualLabel, notes);
  }

  if (feedback) {
    return (
      <div className="rounded-lg border border-border bg-muted/20 p-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex min-w-0 items-start gap-3">
            <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <CheckCircle2 className="size-4" aria-hidden />
            </span>
            <div className="min-w-0">
              <h3 className="font-medium text-foreground">
                Feedback queued
              </h3>
              <p className="mt-1 text-sm text-muted-foreground">
                {feedbackTypeLabels[feedback.feedbackType]} -{" "}
                {actualLabelText(feedback.actualLabel)}
              </p>
            </div>
          </div>
          <Badge variant="outline" className="w-fit capitalize">
            {feedback.reviewStatus}
          </Badge>
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-border bg-muted/20 p-4">
      <div className="flex flex-col gap-3">
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <MessageSquareText className="size-4" aria-hidden />
          </span>
          <div className="min-w-0">
            <h3 className="font-medium text-foreground">Prediction feedback</h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Mark the scan for dataset review.
            </p>
          </div>
        </div>

        <div className="grid gap-2 sm:grid-cols-2">
          <Button
            type="button"
            variant="outline"
            className="justify-start"
            disabled={isSubmitting}
            onClick={() =>
              void submitFeedback("correct", predictedDiseaseId, null)
            }
          >
            {submittingType === "correct" ? (
              <Loader2 className="size-4 animate-spin" aria-hidden />
            ) : (
              <CheckCircle2 className="size-4" aria-hidden />
            )}
            Correct
          </Button>
          <Button
            type="button"
            variant="outline"
            className="justify-start"
            disabled={isSubmitting}
            onClick={() => openDetailedFeedback("wrong_prediction")}
          >
            <AlertTriangle className="size-4" aria-hidden />
            Wrong disease
          </Button>
          <Button
            type="button"
            variant="outline"
            className="justify-start"
            disabled={isSubmitting}
            onClick={() => openDetailedFeedback("not_cocoa_leaf")}
          >
            <Leaf className="size-4" aria-hidden />
            Not cocoa leaf
          </Button>
          <Button
            type="button"
            variant="outline"
            className="justify-start"
            disabled={isSubmitting}
            onClick={() => openDetailedFeedback("poor_quality")}
          >
            <ImageOff className="size-4" aria-hidden />
            Poor photo
          </Button>
        </div>
      </div>

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{dialogTitle}</DialogTitle>
            <DialogDescription>
              Save a correction for model review.
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleDetailedSubmit} className="space-y-4">
            {error ? (
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            ) : null}

            <div className="space-y-2">
              <Label htmlFor="feedback-label">Actual label</Label>
              <Select
                value={actualLabel}
                onValueChange={(value) =>
                  setActualLabel(value as PredictionFeedbackActualLabel)
                }
              >
                <SelectTrigger id="feedback-label" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {actualLabelOptions.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="feedback-notes">Notes</Label>
              <Textarea
                id="feedback-notes"
                value={notes}
                onChange={(event) => setNotes(event.target.value)}
                maxLength={1000}
                placeholder="Example: cocoa pod, screenshot, wrong disease, or blurry farm photo."
              />
            </div>

            <DialogFooter className="mx-0 mb-0 px-0">
              <Button
                type="button"
                variant="outline"
                disabled={isSubmitting}
                onClick={() => setDialogOpen(false)}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? (
                  <>
                    <Loader2 className="size-4 animate-spin" aria-hidden />
                    Sending...
                  </>
                ) : (
                  <>
                    <Send className="size-4" aria-hidden />
                    Submit feedback
                  </>
                )}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
