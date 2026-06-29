import Image from "next/image";
import Link from "next/link";

import { LOGO_ALT, LOGO_HEIGHT, LOGO_SRC, LOGO_WIDTH } from "@/lib/branding";
import { cn } from "@/lib/utils";

const sizeClasses = {
  xs: "h-8 w-auto max-w-[120px]",
  sm: "h-10 w-auto max-w-[140px]",
  md: "h-14 w-auto max-w-[200px]",
  lg: "h-20 w-auto max-w-[280px]",
  xl: "h-28 w-auto max-w-[360px]",
  hero: "h-32 w-auto max-w-[min(100%,420px)] sm:h-40",
} as const;

type LogoProps = {
  size?: keyof typeof sizeClasses;
  className?: string;
  href?: string;
  priority?: boolean;
};

export function Logo({
  size = "sm",
  className,
  href = "/",
  priority = false,
}: LogoProps) {
  const image = (
    <Image
      src={LOGO_SRC}
      alt={LOGO_ALT}
      width={LOGO_WIDTH}
      height={LOGO_HEIGHT}
      preload={priority}
      className={cn("object-contain object-left", sizeClasses[size], className)}
    />
  );

  if (!href) {
    return image;
  }

  return (
    <Link
      href={href}
      className="inline-flex shrink-0 rounded-md outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      {image}
    </Link>
  );
}
