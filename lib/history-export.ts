import { APP_NAME, MODEL_TRAINING_DATASET } from "@/lib/constants";
import type { PredictionHistoryEntry } from "@/types/history";

type HistoryExportOptions = {
  farmerName?: string;
  filterLabel: string;
};

const reportDateFormatter = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function safeFilenamePart(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48);
}

function exportFilename(extension: "csv" | "pdf", filterLabel: string): string {
  const datePart = new Date().toISOString().slice(0, 10);
  const filterPart = safeFilenamePart(filterLabel) || "all";
  return `cocoguard-history-${filterPart}-${datePart}.${extension}`;
}

function csvCell(value: string | number | undefined | null): string {
  const text = String(value ?? "");
  return `"${text.replace(/"/g, '""')}"`;
}

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : reportDateFormatter.format(date);
}

function feedbackSummary(entry: PredictionHistoryEntry): string {
  if (!entry.feedback) return "";
  return [
    entry.feedback.feedbackType.replace(/_/g, " "),
    entry.feedback.actualLabel?.replace(/_/g, " "),
    entry.feedback.reviewStatus,
  ]
    .filter(Boolean)
    .join(" / ");
}

export function downloadHistoryCsv(
  rows: PredictionHistoryEntry[],
  options: HistoryExportOptions,
): void {
  const headers = [
    "Scan ID",
    "Date",
    "Disease",
    "Confidence",
    "Recommendation",
    "Description",
    "Feedback",
    "Model",
    "Dataset",
  ];
  const csvRows = rows.map((entry) => [
    entry.id,
    formatDate(entry.date),
    entry.disease,
    `${entry.confidence}%`,
    entry.recommendation,
    entry.description,
    feedbackSummary(entry),
    entry.model?.label,
    MODEL_TRAINING_DATASET,
  ]);
  const csv = [
    headers.map(csvCell).join(","),
    ...csvRows.map((row) => row.map(csvCell).join(",")),
  ].join("\r\n");

  downloadBlob(
    new Blob([csv], { type: "text/csv;charset=utf-8" }),
    exportFilename("csv", options.filterLabel),
  );
}

function pdfText(value: string | number | undefined | null): string {
  return String(value ?? "")
    .normalize("NFKD")
    .replace(/[^\x20-\x7E]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function escapePdfString(value: string): string {
  return pdfText(value).replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
}

function textCommand(
  text: string,
  x: number,
  y: number,
  size = 10,
  font = "F1",
): string {
  return `BT /${font} ${size} Tf ${x.toFixed(2)} ${y.toFixed(2)} Td (${escapePdfString(
    text,
  )}) Tj ET`;
}

function lineCommand(
  x1: number,
  y1: number,
  x2: number,
  y2: number,
  color = "0.78 0.82 0.73",
): string {
  return `q ${color} RG ${x1.toFixed(2)} ${y1.toFixed(2)} m ${x2.toFixed(
    2,
  )} ${y2.toFixed(2)} l S Q`;
}

function wrapText(text: string | undefined, maxLength: number): string[] {
  const words = pdfText(text).split(" ").filter(Boolean);
  const lines: string[] = [];
  let current = "";

  for (const word of words) {
    if (word.length > maxLength) {
      if (current) lines.push(current);
      lines.push(word.slice(0, maxLength));
      current = word.slice(maxLength);
      continue;
    }

    const next = current ? `${current} ${word}` : word;
    if (next.length > maxLength) {
      lines.push(current);
      current = word;
    } else {
      current = next;
    }
  }

  if (current) lines.push(current);
  return lines.length > 0 ? lines : [""];
}

function buildPdfPages(
  rows: PredictionHistoryEntry[],
  options: HistoryExportOptions,
): string[] {
  const pageWidth = 841.89;
  const pageHeight = 595.28;
  const marginX = 40;
  const bottomY = 44;
  const pages: string[] = [];
  let commands: string[] = [];
  let y = pageHeight - 42;
  let pageNumber = 1;

  const finishPage = () => {
    commands.push(lineCommand(marginX, 36, pageWidth - marginX, 36));
    commands.push(
      textCommand(
        `${APP_NAME} field report - Page ${pageNumber}`,
        marginX,
        22,
        8,
      ),
    );
    pages.push(commands.join("\n"));
    pageNumber += 1;
  };

  const startPage = () => {
    commands = [
      textCommand(APP_NAME, marginX, y, 22, "F2"),
      textCommand("Prediction History Report", marginX, y - 24, 14, "F2"),
      textCommand(`Generated: ${formatDate(new Date().toISOString())}`, 540, y, 9),
      textCommand(`Farmer: ${options.farmerName || "Signed-in user"}`, 540, y - 15, 9),
      textCommand(`Filter: ${options.filterLabel}`, 540, y - 30, 9),
      textCommand(`Dataset: ${MODEL_TRAINING_DATASET}`, 540, y - 45, 9),
      lineCommand(marginX, y - 58, pageWidth - marginX, y - 58, "0.10 0.36 0.18"),
    ];
    y = pageHeight - 120;
    commands.push(textCommand("Date", marginX, y, 9, "F2"));
    commands.push(textCommand("Disease", 170, y, 9, "F2"));
    commands.push(textCommand("Confidence", 310, y, 9, "F2"));
    commands.push(textCommand("Recommendation", 405, y, 9, "F2"));
    commands.push(lineCommand(marginX, y - 8, pageWidth - marginX, y - 8));
    y -= 25;
  };

  const newPage = () => {
    finishPage();
    y = pageHeight - 42;
    startPage();
  };

  startPage();

  if (rows.length === 0) {
    commands.push(
      textCommand("No prediction records matched this export.", marginX, y, 10),
    );
  }

  rows.forEach((entry) => {
    const recommendationLines = wrapText(entry.recommendation, 76);
    const diseaseLines = wrapText(entry.disease, 22);
    const lineCount = Math.max(recommendationLines.length, diseaseLines.length, 1);
    const rowHeight = lineCount * 13 + 18;

    if (y - rowHeight < bottomY) {
      newPage();
    }

    commands.push(textCommand(formatDate(entry.date), marginX, y, 9));
    diseaseLines.forEach((line, index) => {
      commands.push(textCommand(line, 170, y - index * 13, 9));
    });
    commands.push(textCommand(`${entry.confidence}%`, 310, y, 9, "F2"));
    recommendationLines.forEach((line, index) => {
      commands.push(textCommand(line, 405, y - index * 13, 9));
    });

    const feedback = feedbackSummary(entry);
    if (feedback) {
      commands.push(textCommand(`Feedback: ${feedback}`, 405, y - lineCount * 13, 8));
    }

    y -= rowHeight;
    commands.push(lineCommand(marginX, y + 8, pageWidth - marginX, y + 8));
  });

  finishPage();
  return pages;
}

function buildPdfDocument(pageStreams: string[]): string {
  const pageWidth = 841.89;
  const pageHeight = 595.28;
  const pageIds = pageStreams.map((_, index) => 6 + index * 2);
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    `<< /Type /Pages /Kids [${pageIds.map((id) => `${id} 0 R`).join(" ")}] /Count ${
      pageStreams.length
    } >>`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
  ];

  pageStreams.forEach((stream, index) => {
    const contentId = 5 + index * 2;
    objects.push(`<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`);
    objects.push(
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${pageWidth} ${pageHeight}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${contentId} 0 R >>`,
    );
  });

  let pdf = "%PDF-1.4\n";
  const offsets = [0];

  objects.forEach((object, index) => {
    offsets.push(pdf.length);
    pdf += `${index + 1} 0 obj\n${object}\nendobj\n`;
  });

  const xrefOffset = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n`;
  pdf += "0000000000 65535 f \n";
  offsets.slice(1).forEach((offset) => {
    pdf += `${String(offset).padStart(10, "0")} 00000 n \n`;
  });
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF`;

  return pdf;
}

export function downloadHistoryPdf(
  rows: PredictionHistoryEntry[],
  options: HistoryExportOptions,
): void {
  const pdf = buildPdfDocument(buildPdfPages(rows, options));
  downloadBlob(
    new Blob([pdf], { type: "application/pdf" }),
    exportFilename("pdf", options.filterLabel),
  );
}
