import { LandingHero } from "@/components/landing/landing-hero";
import { LandingWorkflow } from "@/components/landing/landing-workflow";

export default function HomePage() {
  return (
    <main className="flex-1">
      <LandingHero />
      <LandingWorkflow />
    </main>
  );
}
