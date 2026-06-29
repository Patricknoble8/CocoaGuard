import { getPasswordStrength } from "@/lib/validations/profile-schemas";
import { cn } from "@/lib/utils";

type PasswordStrengthProps = {
  password: string;
};

export function PasswordStrength({ password }: PasswordStrengthProps) {
  if (!password) return null;

  const { score, label } = getPasswordStrength(password);
  const bars = 5;

  return (
    <div className="space-y-2" aria-live="polite">
      <div className="flex gap-1">
        {Array.from({ length: bars }).map((_, index) => (
          <div
            key={index}
            className={cn(
              "h-1.5 flex-1 rounded-full transition-colors",
              index < score ? "bg-primary" : "bg-muted",
            )}
          />
        ))}
      </div>
      <p className="text-xs text-muted-foreground">
        Password strength:{" "}
        <span className="font-medium text-foreground">{label}</span>
      </p>
    </div>
  );
}
