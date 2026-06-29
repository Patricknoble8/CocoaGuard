import {
  Camera,
  ClipboardCheck,
  Stethoscope,
} from "lucide-react";

const workflowSteps = [
  {
    icon: Camera,
    title: "Upload a clear photo",
    description:
      "Photograph one cocoa leaf in good light and upload it for analysis.",
  },
  {
    icon: Stethoscope,
    title: "Receive an assessment",
    description:
      "Review the likely condition and confidence score in moments.",
  },
  {
    icon: ClipboardCheck,
    title: "Take informed action",
    description:
      "Use practical guidance and saved scan history to support field decisions.",
  },
] as const;

export function LandingWorkflow() {
  return (
    <section className="border-b border-border bg-background py-14 sm:py-18">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-sm font-semibold uppercase tracking-[0.16em] text-primary">
            How it works
          </p>
          <h2 className="mt-3 text-2xl font-semibold leading-tight text-foreground sm:text-3xl">
            From photo to practical guidance
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-muted-foreground sm:text-base">
            A focused workflow designed to help field teams move from an image
            to a clearer next step.
          </p>
        </div>

        <ol className="mt-10 grid gap-4 md:grid-cols-3">
          {workflowSteps.map(({ icon: Icon, title, description }, index) => (
            <li
              key={title}
              className="relative rounded-xl border border-border/80 bg-card p-6 shadow-sm"
            >
              <span className="flex size-11 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <Icon className="size-5" aria-hidden />
              </span>
              <p className="absolute right-5 top-5 text-xs font-semibold uppercase tracking-wider text-muted-foreground/70">
                {String(index + 1).padStart(2, "0")}
              </p>
              <h3 className="mt-5 text-lg font-semibold leading-snug text-foreground">
                {title}
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                {description}
              </p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
