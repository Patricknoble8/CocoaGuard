"use client";

import { Loader2, Scan } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { logUserActivity } from "@/components/providers/auth-provider";
import { ImageUploader } from "@/components/upload/image-uploader";
import { PredictionResultCard } from "@/components/upload/prediction-result-card";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useAuth } from "@/hooks/use-auth";
import { MODEL_TRAINING_DATASET } from "@/lib/constants";
import {
  analyzeAndSaveLeafImage,
  PredictionApiError,
} from "@/services/predictions-api";
import type { PredictionHistoryEntry } from "@/types/history";
import type { PredictionResult } from "@/types/prediction";

export function UploadAnalyzer() {
  const { authError, isLoading: isAuthLoading, user } = useAuth();
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const previewUrlRef = useRef<string | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [result, setResult] = useState<PredictionResult | null>(null);
  const [historyEntry, setHistoryEntry] =
    useState<PredictionHistoryEntry | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [errorStatus, setErrorStatus] = useState<number | undefined>();

  const updatePreviewUrl = useCallback((nextUrl: string | null) => {
    if (previewUrlRef.current) {
      URL.revokeObjectURL(previewUrlRef.current);
    }
    previewUrlRef.current = nextUrl;
    setPreviewUrl(nextUrl);
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrlRef.current) {
        URL.revokeObjectURL(previewUrlRef.current);
      }
    };
  }, []);

  const handleImageSelect = useCallback((file: File) => {
    setImageFile(file);
    updatePreviewUrl(URL.createObjectURL(file));
    setResult(null);
    setHistoryEntry(null);
    setError(null);
    setErrorStatus(undefined);
  }, [updatePreviewUrl]);

  const handleClear = useCallback(() => {
    setImageFile(null);
    updatePreviewUrl(null);
    setResult(null);
    setHistoryEntry(null);
    setError(null);
    setErrorStatus(undefined);
    setIsAnalyzing(false);
  }, [updatePreviewUrl]);

  const handleAnalyze = useCallback(async () => {
    if (!imageFile || isAnalyzing) return;

    if (!user) {
      setError("Sign in to analyze and save leaf predictions.");
      return;
    }

    setIsAnalyzing(true);
    setError(null);
    setErrorStatus(undefined);
    setResult(null);
    setHistoryEntry(null);

    try {
      const {
        result: prediction,
        historyEntry: savedHistoryEntry,
      } = await analyzeAndSaveLeafImage(imageFile);
      setResult(prediction);
      setHistoryEntry(savedHistoryEntry);
      await logUserActivity("Uploaded Cocoa Leaf Image");
      toast.success("Prediction saved to your history.");
    } catch (err) {
      const message =
        err instanceof PredictionApiError
          ? err.message
          : "Analysis failed. Please try again.";
      setError(message);
      setErrorStatus(err instanceof PredictionApiError ? err.status : undefined);
    } finally {
      setIsAnalyzing(false);
    }
  }, [imageFile, isAnalyzing, user]);

  const uploadDisabled = isAnalyzing || isAuthLoading || !user;

  return (
    <div className="grid gap-6 lg:grid-cols-2 lg:items-start">
      <Card>
        <CardHeader>
          <CardTitle>Upload leaf image</CardTitle>
          <CardDescription>
            Add a close-up cocoa leaf photo for CNN analysis trained from the{" "}
            {MODEL_TRAINING_DATASET}.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {isAuthLoading ? (
            <p className="rounded-lg border border-dashed border-border bg-muted/30 p-3 text-sm text-muted-foreground">
              Checking account...
            </p>
          ) : authError ? (
            <Alert variant="destructive">
              <AlertTitle>Local account service unavailable</AlertTitle>
              <AlertDescription>{authError}</AlertDescription>
            </Alert>
          ) : !user ? (
            <p className="rounded-lg border border-dashed border-border bg-muted/30 p-3 text-sm text-muted-foreground">
              Sign in to upload and analyze leaf images.
            </p>
          ) : null}

          <ImageUploader
            previewUrl={previewUrl}
            disabled={uploadDisabled}
            onImageSelect={handleImageSelect}
            onClear={handleClear}
          />

          <Button
            type="button"
            size="lg"
            className="w-full gap-2"
            disabled={!imageFile || uploadDisabled}
            onClick={handleAnalyze}
          >
            {isAnalyzing ? (
              <>
                <Loader2 className="size-4 animate-spin" aria-hidden />
                Analyzing with CNN...
              </>
            ) : (
              <>
                <Scan className="size-4" aria-hidden />
                Analyze with CNN
              </>
            )}
          </Button>

          {error ? (
            <Alert variant="destructive">
              <AlertTitle>
                {errorStatus === 422 ? "Image not accepted" : "Analysis unavailable"}
              </AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          ) : null}
        </CardContent>
      </Card>

      <div className="space-y-4">
        {isAnalyzing ? (
          <Card className="flex min-h-[280px] flex-col items-center justify-center border-dashed">
            <CardContent className="flex flex-col items-center gap-4 py-12 text-center">
              <Loader2
                className="size-10 animate-spin text-primary"
                aria-hidden
              />
              <div>
                <p className="font-medium text-foreground">
                  Running CNN analysis...
                </p>
                <p className="mt-1 text-sm text-muted-foreground">
                  Checking disease patterns and preparing confidence plus
                  treatment guidance.
                </p>
              </div>
            </CardContent>
          </Card>
        ) : result ? (
          <PredictionResultCard
            initialFeedback={historyEntry?.feedback}
            predictionId={historyEntry?.id}
            result={result}
          />
        ) : (
          <Card className="flex min-h-[280px] flex-col items-center justify-center border-dashed bg-muted/20">
            <CardContent className="flex flex-col items-center gap-3 py-12 text-center text-muted-foreground">
              <Scan className="size-10 opacity-40" aria-hidden />
              <p className="max-w-xs text-sm">
                Upload a leaf image and tap{" "}
                <span className="font-medium text-foreground">
                  Analyze with CNN
                </span>{" "}
                to see the prediction here.
              </p>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
