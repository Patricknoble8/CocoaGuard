import Image from "next/image";

import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button-link";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { getDiseaseStyle } from "@/lib/diseases";
import { cn } from "@/lib/utils";
import type { PredictionHistoryEntry } from "@/types/history";

const dateFormatter = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

type RecentActivityProps = {
  items: PredictionHistoryEntry[];
};

export function RecentActivity({ items }: RecentActivityProps) {
  return (
    <Card>
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <CardTitle>Recent activity</CardTitle>
          <CardDescription>Latest leaf scans and predictions.</CardDescription>
        </div>
        <ButtonLink href="/history" variant="outline" size="sm">
          View all history
        </ButtonLink>
      </CardHeader>
      <CardContent>
        <ul className="divide-y divide-border">
          {items.length === 0 ? (
            <li className="py-8 text-center text-sm text-muted-foreground">
              No scans yet. Upload a leaf image to see activity here.
            </li>
          ) : (
            items.map((entry) => {
            const style = getDiseaseStyle(entry.diseaseId);
            return (
              <li
                key={entry.id}
                className="flex items-center gap-4 py-3 first:pt-0 last:pb-0"
              >
                <div className="relative size-11 shrink-0 overflow-hidden rounded-md border border-border bg-muted">
                  <Image
                    src={entry.imageUrl}
                    alt=""
                    fill
                    className="object-cover"
                    unoptimized
                  />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-foreground">
                    {entry.disease}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {dateFormatter.format(new Date(entry.date))}
                  </p>
                </div>
                <Badge className={cn("shrink-0", style.badgeClassName)}>
                  {entry.confidence}%
                </Badge>
              </li>
            );
          })
          )}
        </ul>
      </CardContent>
    </Card>
  );
}
