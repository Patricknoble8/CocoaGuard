"use client";

import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { diseaseKnowledgeEntries } from "@/lib/disease-knowledge";
import { cn } from "@/lib/utils";
import type { DiseaseKnowledgeSection } from "@/types/disease-knowledge";

function KnowledgeSectionCard({ section }: { section: DiseaseKnowledgeSection }) {
  return (
    <Card size="sm" className="h-full bg-muted/20">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-semibold">{section.title}</CardTitle>
      </CardHeader>
      <CardContent>
        <ul className="list-disc space-y-1.5 pl-4 text-sm leading-relaxed text-muted-foreground">
          {section.items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

export function DiseaseKnowledgeBase() {
  return (
    <Accordion
      defaultValue={[diseaseKnowledgeEntries[0]?.id]}
      className="rounded-xl border border-border bg-card px-4 sm:px-6"
    >
      {diseaseKnowledgeEntries.map((entry) => (
        <AccordionItem key={entry.id} value={entry.id}>
          <AccordionTrigger className="py-4 hover:no-underline">
            <span className="flex flex-col items-start gap-2 pr-4 text-left sm:flex-row sm:items-center sm:gap-3">
              <Badge className={cn("shrink-0", entry.badgeClassName)}>
                {entry.name}
              </Badge>
              <span className="text-sm font-normal text-muted-foreground">
                {entry.summary}
              </span>
            </span>
          </AccordionTrigger>
          <AccordionContent className="pb-6">
            <div className="grid gap-3 sm:grid-cols-2">
              {entry.sections.map((section) => (
                <KnowledgeSectionCard key={section.title} section={section} />
              ))}
            </div>
          </AccordionContent>
        </AccordionItem>
      ))}
    </Accordion>
  );
}
