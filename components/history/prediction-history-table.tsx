"use client";

import Image from "next/image";
import { Download, FileText } from "lucide-react";
import { useMemo, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useAuth } from "@/hooks/use-auth";
import { usePredictions } from "@/hooks/use-predictions";
import { diseaseStyles, getDiseaseStyle } from "@/lib/diseases";
import { downloadHistoryCsv, downloadHistoryPdf } from "@/lib/history-export";
import { cn } from "@/lib/utils";
import type { PredictionFeedbackSummary } from "@/types/feedback";
import type { DiseaseFilterValue } from "@/types/history";
import type { DiseaseId } from "@/types/prediction";

const dateFormatter = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

const filterOptions: { value: DiseaseFilterValue; label: string }[] = [
  { value: "all", label: "All diseases" },
  ...(
    Object.entries(diseaseStyles) as [DiseaseId, (typeof diseaseStyles)[DiseaseId]][]
  ).map(([id, style]) => ({
    value: id as DiseaseFilterValue,
    label: style.label,
  })),
];

const feedbackLabels: Record<PredictionFeedbackSummary["feedbackType"], string> = {
  correct: "Correct",
  wrong_prediction: "Wrong disease",
  not_cocoa_leaf: "Not cocoa leaf",
  poor_quality: "Poor photo",
  other: "Other",
};

function feedbackText(feedback: PredictionFeedbackSummary): string {
  return `${feedbackLabels[feedback.feedbackType]} feedback`;
}

export function PredictionHistoryTable() {
  const { user } = useAuth();
  const { predictions: allRows, isLoading, error } = usePredictions();
  const [diseaseFilter, setDiseaseFilter] = useState<DiseaseFilterValue>("all");

  const filteredRows = useMemo(() => {
    if (diseaseFilter === "all") return allRows;
    return allRows.filter((entry) => entry.diseaseId === diseaseFilter);
  }, [allRows, diseaseFilter]);
  const filterLabel =
    filterOptions.find((option) => option.value === diseaseFilter)?.label ??
    "All diseases";

  if (!user) {
    return (
      <Card>
        <CardContent className="py-12 text-center text-sm text-muted-foreground">
          Sign in to view your prediction history.
        </CardContent>
      </Card>
    );
  }

  if (isLoading) {
    return (
      <Card>
        <CardContent className="py-12 text-center text-sm text-muted-foreground">
          Loading prediction history…
        </CardContent>
      </Card>
    );
  }

  if (error) {
    return (
      <Card>
        <CardContent className="py-12 text-center text-sm text-destructive">
          {error}
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <CardTitle>Past predictions</CardTitle>
          <p className="mt-1 text-sm text-muted-foreground">
            {filteredRows.length} of {allRows.length} records
          </p>
        </div>
        <div className="flex flex-col gap-3 sm:items-end">
          <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-2"
              disabled={filteredRows.length === 0}
              onClick={() =>
                downloadHistoryPdf(filteredRows, {
                  farmerName: user.name,
                  filterLabel,
                })
              }
            >
              <FileText className="size-4" aria-hidden />
              Export PDF
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-2"
              disabled={filteredRows.length === 0}
              onClick={() =>
                downloadHistoryCsv(filteredRows, {
                  farmerName: user.name,
                  filterLabel,
                })
              }
            >
              <Download className="size-4" aria-hidden />
              Export CSV
            </Button>
          </div>
          <div className="flex flex-col gap-1.5 sm:items-end">
            <label
              htmlFor="disease-filter"
              className="text-xs font-medium text-muted-foreground"
            >
              Filter by disease
            </label>
            <Select
              value={diseaseFilter}
              onValueChange={(value) =>
                setDiseaseFilter(value as DiseaseFilterValue)
              }
            >
              <SelectTrigger
                id="disease-filter"
                className="w-full min-w-[14rem] sm:w-56"
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {filterOptions.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
      </CardHeader>
      <CardContent className="px-0 pb-0 sm:px-0">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Date</TableHead>
              <TableHead>Image</TableHead>
              <TableHead>Disease & recommendation</TableHead>
              <TableHead className="text-right">Confidence</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {filteredRows.length === 0 ? (
              <TableRow>
                <TableCell
                  colSpan={4}
                  className="h-24 text-center text-muted-foreground"
                >
                  {allRows.length === 0
                    ? "No predictions yet. Upload a leaf image to get started."
                    : "No predictions match this filter."}
                </TableCell>
              </TableRow>
            ) : (
              filteredRows.map((entry) => {
                const style = getDiseaseStyle(entry.diseaseId);
                return (
                  <TableRow key={entry.id}>
                    <TableCell className="whitespace-nowrap font-medium">
                      {dateFormatter.format(new Date(entry.date))}
                    </TableCell>
                    <TableCell>
                      <div className="relative size-12 overflow-hidden rounded-md border border-border bg-muted">
                        <Image
                          src={entry.imageUrl}
                          alt={`Leaf scan ${entry.id}`}
                          fill
                          className="object-cover"
                          unoptimized
                        />
                      </div>
                    </TableCell>
                    <TableCell className="min-w-[18rem] whitespace-normal">
                      <Badge
                        className={cn("font-medium", style.badgeClassName)}
                      >
                        {entry.disease}
                      </Badge>
                      {entry.recommendation ? (
                        <p className="mt-2 max-w-md text-xs leading-relaxed text-muted-foreground">
                          {entry.recommendation}
                        </p>
                      ) : null}
                      {entry.feedback ? (
                        <div className="mt-2 flex flex-wrap items-center gap-2">
                          <Badge variant="outline">
                            {feedbackText(entry.feedback)}
                          </Badge>
                          <span className="text-xs capitalize text-muted-foreground">
                            {entry.feedback.reviewStatus}
                          </span>
                        </div>
                      ) : null}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      <span className="font-semibold text-foreground">
                        {entry.confidence}%
                      </span>
                    </TableCell>
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}
