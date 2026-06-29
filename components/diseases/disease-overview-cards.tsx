import { Badge } from "@/components/ui/badge";
import { Card, CardDescription, CardHeader } from "@/components/ui/card";
import { diseaseKnowledgeEntries } from "@/lib/disease-knowledge";
import { cn } from "@/lib/utils";

/** Quick-reference cards shown above the detailed accordion. */
export function DiseaseOverviewCards() {
  return (
    <ul className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {diseaseKnowledgeEntries.map((entry) => (
        <li key={entry.id}>
          <Card size="sm" className="h-full">
            <CardHeader>
              <Badge className={cn("w-fit", entry.badgeClassName)}>
                {entry.name}
              </Badge>
              <CardDescription className="line-clamp-4 text-xs leading-relaxed">
                {entry.summary}
              </CardDescription>
            </CardHeader>
          </Card>
        </li>
      ))}
    </ul>
  );
}
