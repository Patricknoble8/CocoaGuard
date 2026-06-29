import Image from "next/image";
import { ArrowRight, ShieldCheck } from "lucide-react";

import { ButtonLink } from "@/components/ui/button-link";
import {
  LANDING_CTA_LABEL,
  LANDING_HERO_SUBTITLE,
  LANDING_HERO_TITLE,
} from "@/lib/constants";

export function LandingHero() {
  return (
    <section className="relative isolate overflow-hidden border-b border-border bg-foreground text-white">
      <Image
        src="/cocoa-local-diagnostics-hero.png"
        alt="A cocoa leaf being inspected for signs of disease"
        fill
        preload
        sizes="100vw"
        className="absolute inset-0 -z-20 object-cover object-right"
      />
      <div
        className="absolute inset-0 -z-10 bg-[linear-gradient(90deg,rgba(8,18,12,0.96)_0%,rgba(8,18,12,0.86)_42%,rgba(8,18,12,0.38)_72%,rgba(8,18,12,0.14)_100%)]"
        aria-hidden
      />

      <div className="mx-auto max-w-7xl px-4 py-20 sm:px-6 sm:py-24 lg:px-8 lg:py-28">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3.5 py-1.5 text-sm font-medium text-white/90 backdrop-blur-sm">
            <ShieldCheck className="size-4 text-emerald-300" aria-hidden />
            Cocoa leaf health assessment
          </div>

          <h1 className="mt-6 max-w-xl text-balance text-4xl font-semibold leading-[1.08] text-white sm:text-5xl lg:text-6xl">
            {LANDING_HERO_TITLE}
          </h1>

          <p className="mt-6 max-w-xl text-pretty text-base leading-relaxed text-white/80 sm:text-lg">
            {LANDING_HERO_SUBTITLE}
          </p>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <ButtonLink
              href="/upload"
              size="lg"
              className="h-12 min-w-[12rem] gap-2 px-6 text-base shadow-lg"
            >
              {LANDING_CTA_LABEL}
              <ArrowRight className="size-4" aria-hidden />
            </ButtonLink>
            <ButtonLink
              href="/diseases"
              size="lg"
              variant="outline"
              className="h-12 border-white/25 bg-white/10 px-6 text-base text-white hover:bg-white/20 hover:text-white"
            >
              View disease guide
            </ButtonLink>
          </div>
        </div>
      </div>
    </section>
  );
}
