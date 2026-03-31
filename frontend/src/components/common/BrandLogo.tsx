import { cn } from "@/utils/cn";

type BrandLogoProps = {
  className?: string;
  imageClassName?: string;
  glowClassName?: string;
  alt?: string;
};

export function BrandLogo({
  className,
  imageClassName,
  glowClassName,
  alt = "pianella logo",
}: BrandLogoProps) {
  return (
    <div className={cn("relative isolate", className)}>
      <div
        className={cn(
          "pointer-events-none absolute inset-2 -z-10 rounded-[inherit] bg-[radial-gradient(circle_at_18%_16%,rgba(217,70,239,0.34),transparent_38%),radial-gradient(circle_at_82%_18%,rgba(96,165,250,0.24),transparent_34%),radial-gradient(circle_at_74%_76%,rgba(34,211,238,0.28),transparent_34%),radial-gradient(circle_at_42%_88%,rgba(251,191,36,0.16),transparent_32%)] blur-2xl opacity-95",
          glowClassName
        )}
      />
      <img
        src="/logo.png"
        alt={alt}
        className={cn("h-full w-full rounded-[inherit] object-contain drop-shadow-[0_18px_36px_rgba(2,6,23,0.46)]", imageClassName)}
      />
    </div>
  );
}
