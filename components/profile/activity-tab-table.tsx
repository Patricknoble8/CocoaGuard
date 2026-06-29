"use client";

import { useAuth } from "@/hooks/use-auth";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { ActivityStatus } from "@/types/profile";
import { cn } from "@/lib/utils";

const dateFormatter = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

function statusVariant(
  status: ActivityStatus,
): "default" | "secondary" | "destructive" {
  if (status === "completed") return "default";
  if (status === "pending") return "secondary";
  return "destructive";
}

export function ActivityTabTable() {
  const { activities } = useAuth();

  return (
    <Card>
      <CardHeader>
        <CardTitle>Recent activity</CardTitle>
        <CardDescription>
          A log of your recent actions on CocoaGuard.
        </CardDescription>
      </CardHeader>
      <CardContent className="px-0">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Date</TableHead>
              <TableHead>Activity</TableHead>
              <TableHead className="text-right">Status</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {activities.length === 0 ? (
              <TableRow>
                <TableCell
                  colSpan={3}
                  className="h-24 text-center text-muted-foreground"
                >
                  No activity recorded yet.
                </TableCell>
              </TableRow>
            ) : (
              activities.map((entry) => (
                <TableRow key={entry.id}>
                  <TableCell className="whitespace-nowrap">
                    {dateFormatter.format(new Date(entry.date))}
                  </TableCell>
                  <TableCell>{entry.activity}</TableCell>
                  <TableCell className="text-right">
                    <Badge
                      variant={statusVariant(entry.status)}
                      className={cn(
                        entry.status === "completed" &&
                          "bg-primary/10 text-primary hover:bg-primary/10",
                      )}
                    >
                      {entry.status}
                    </Badge>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}
