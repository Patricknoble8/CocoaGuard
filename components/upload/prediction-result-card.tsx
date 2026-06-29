"use client";

import { AlertCircle, CheckCircle2, Cpu, Lightbulb } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { PredictionFeedbackPanel } from "@/components/upload/prediction-feedback-panel";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Progress,
  ProgressIndicator,
  ProgressLabel,
  ProgressTrack,
  ProgressValue,
} from "@/components/ui/progress";
import { MODEL_TRAINING_DATASET } from "@/lib/constants";
import { getDiseaseStyle } from "@/lib/diseases";
import { cn } from "@/lib/utils";
import type { PredictionFeedbackSummary } from "@/types/feedback";
import type { PredictionResult } from "@/types/prediction";

type PredictionResultCardProps = {
  initialFeedback?: PredictionFeedbackSummary;
  predictionId?: string;
  result: PredictionResult;
};

export function PredictionResultCard({
  initialFeedback,
  predictionId,
  result,
}: PredictionResultCardProps) {
  const style = getDiseaseStyle(result.diseaseId);

  return (
    <Card
      className={cn(
        "ring-2 ring-offset-2 ring-offset-background",
        style.ringClassName,
      )}
    >
      <CardHeader className="gap-4 border-b border-border/60 pb-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-2">
            <p className="text-xs font-medium uppercase text-muted-foreground">
              Prediction result
            </p>
            <CardTitle className="text-2xl sm:text-3xl">
              {result.disease}
            </CardTitle>
            <Badge
              className={cn("px-3 py-1 text-sm", style.badgeClassName)}
            >
              {style.label}
            </Badge>
          </div>
          <div className="flex flex-col gap-2 sm:items-end">
            <div className="flex items-center gap-2 rounded-lg bg-primary/5 px-3 py-2 text-sm text-primary">
              <CheckCircle2 className="size-4 shrink-0" aria-hidden />
              <span className="font-medium">Analysis complete</span>
            </div>
            <div className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
              <Cpu className="size-3.5 shrink-0" aria-hidden />
              <span>{result.model.label}</span>
            </div>
          </div>
        </div>
        <CardDescription className="text-base leading-relaxed">
          {result.description}
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-6 pt-2">
        <div className="space-y-3">
          <Progress value={result.confidence} className="flex-col gap-2">
            <div className="flex w-full items-center justify-between gap-2">
              <ProgressLabel>CNN model confidence</ProgressLabel>
              <ProgressValue>
                {(value) =>
                  typeof value === "number"
                    ? `${value}%`
                    : value ?? `${result.confidence}%`
                }
              </ProgressValue>
            </div>
            <ProgressTrack className="h-3">
              <ProgressIndicator
                className={cn("rounded-full", style.progressClassName)}
              />
            </ProgressTrack>
          </Progress>
          <p className="text-xs text-muted-foreground">
            Confidence reflects how strongly the CNN matched visual disease
            patterns for this class.
          </p>
        </div>

        <dl className="grid gap-3 border-t border-border/60 pt-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <dt className="text-xs font-medium uppercase text-muted-foreground">
              Architecture
            </dt>
            <dd className="mt-1 font-medium text-foreground">
              {result.model.architectureName}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase text-muted-foreground">
              Model
            </dt>
            <dd className="mt-1 font-medium text-foreground">
              {result.model.label}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase text-muted-foreground">
              Version
            </dt>
            <dd className="mt-1 font-medium text-foreground">
              {result.model.version ?? "Current"}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase text-muted-foreground">
              Dataset
            </dt>
            <dd className="mt-1 font-medium text-foreground">
              {MODEL_TRAINING_DATASET}
            </dd>
          </div>
        </dl>

        <div className="rounded-xl border border-primary/20 bg-primary/5 p-4 sm:p-5">
          <div className="flex gap-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/15 text-primary">
              <Lightbulb className="size-4" aria-hidden />
            </span>
            <div className="min-w-0 space-y-1">
              <h3 className="flex items-center gap-2 font-medium text-foreground">
                Treatment recommendation
              </h3>
              <p className="text-sm leading-relaxed text-muted-foreground">
                {result.recommendation}
              </p>
            </div>
          </div>
        </div>

        <PredictionFeedbackPanel
          key={predictionId ?? result.diseaseId}
          initialFeedback={initialFeedback}
          predictionId={predictionId}
          predictedDiseaseId={result.diseaseId}
        />

        <p className="flex items-start gap-2 text-xs text-muted-foreground">
          <AlertCircle className="mt-0.5 size-3.5 shrink-0" aria-hidden />
          Confirm diagnoses with a local agronomist before treatment decisions.
        </p>
      </CardContent>
    </Card>
  );
}
