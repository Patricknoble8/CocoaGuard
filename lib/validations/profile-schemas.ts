import { z } from "zod";

import { MIN_PASSWORD_LENGTH } from "@/lib/auth-constants";

const phoneRegex = /^[+]?[\d\s()-]{7,20}$/;

export const profileFormSchema = z.object({
  name: z.string().min(2, "Full name must be at least 2 characters."),
  email: z.string().email("Enter a valid email address."),
  phone: z
    .string()
    .min(1, "Phone number is required.")
    .regex(phoneRegex, "Enter a valid phone number."),
  region: z.string().min(1, "Select a region."),
  district: z.string().min(1, "District is required."),
});

export const farmFormSchema = z.object({
  name: z.string().min(2, "Farm name must be at least 2 characters."),
  size: z.number().positive("Farm size must be greater than 0."),
  sizeUnit: z.enum(["acres", "hectares"]),
  treeCount: z
    .number()
    .int("Must be a whole number.")
    .nonnegative("Cannot be negative."),
  location: z.string().min(2, "Farm location is required."),
  gpsCoordinates: z.string().optional(),
});

export const securityFormSchema = z
  .object({
    currentPassword: z.string().min(1, "Current password is required."),
    newPassword: z
      .string()
      .min(
        MIN_PASSWORD_LENGTH,
        `Password must be at least ${MIN_PASSWORD_LENGTH} characters.`,
      ),
    confirmPassword: z.string().min(1, "Please confirm your new password."),
  })
  .refine((data) => data.newPassword === data.confirmPassword, {
    message: "Passwords do not match.",
    path: ["confirmPassword"],
  });

export const notificationsFormSchema = z.object({
  email: z.boolean(),
  diseaseAlerts: z.boolean(),
  predictionReports: z.boolean(),
  systemUpdates: z.boolean(),
  sms: z.boolean(),
});

export type ProfileFormValues = z.infer<typeof profileFormSchema>;
export type FarmFormValues = z.infer<typeof farmFormSchema>;
export type SecurityFormValues = z.infer<typeof securityFormSchema>;
export type NotificationsFormValues = z.infer<typeof notificationsFormSchema>;

export const PROFILE_IMAGE_MAX_BYTES = 5 * 1024 * 1024;
export const PROFILE_IMAGE_ACCEPT = {
  "image/jpeg": [".jpg", ".jpeg"],
  "image/png": [".png"],
  "image/webp": [".webp"],
} as const;

export function validateProfileImage(file: File): string | null {
  const allowed = ["image/jpeg", "image/png", "image/webp"];
  if (!allowed.includes(file.type)) {
    return "Only JPG, PNG, and WEBP images are allowed.";
  }
  if (file.size > PROFILE_IMAGE_MAX_BYTES) {
    return "Image must be smaller than 5MB.";
  }
  return null;
}

export function getPasswordStrength(password: string): {
  score: number;
  label: string;
} {
  let score = 0;
  if (password.length >= 8) score += 1;
  if (password.length >= 12) score += 1;
  if (/[A-Z]/.test(password) && /[a-z]/.test(password)) score += 1;
  if (/\d/.test(password)) score += 1;
  if (/[^A-Za-z0-9]/.test(password)) score += 1;

  const labels = ["Very weak", "Weak", "Fair", "Good", "Strong", "Very strong"];
  return { score, label: labels[score] ?? "Very weak" };
}
