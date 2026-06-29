"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";

import { PasswordInput } from "@/components/profile/password-input";
import { PasswordStrength } from "@/components/profile/password-strength";
import { useAuth } from "@/hooks/use-auth";
import {
  securityFormSchema,
  type SecurityFormValues,
} from "@/lib/validations/profile-schemas";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Label } from "@/components/ui/label";

const dateFormatter = new Intl.DateTimeFormat("en-US", {
  dateStyle: "long",
  timeStyle: "short",
});

export function SecurityTabForm() {
  const { user, changePassword, sendPasswordReset } = useAuth();
  const [isSendingReset, setIsSendingReset] = useState(false);

  const form = useForm<SecurityFormValues>({
    resolver: zodResolver(securityFormSchema),
    defaultValues: {
      currentPassword: "",
      newPassword: "",
      confirmPassword: "",
    },
  });

  const newPassword = form.watch("newPassword");

  async function onSubmit(values: SecurityFormValues) {
    const result = await changePassword({
      currentPassword: values.currentPassword,
      newPassword: values.newPassword,
    });
    if (result.error) {
      toast.error(result.error);
      return;
    }
    form.reset();
    toast.success("Password updated successfully.");
  }

  async function handleSendResetEmail() {
    if (!user?.email) {
      toast.error("Your account does not have an email address.");
      return;
    }

    setIsSendingReset(true);
    const result = await sendPasswordReset(user.email);
    setIsSendingReset(false);

    if (result.error) {
      toast.error(result.error);
      return;
    }

    toast.success("Password reset email sent.");
  }

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = form;

  if (!user) return null;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Security</CardTitle>
        <CardDescription>
          Last password change:{" "}
          {dateFormatter.format(new Date(user.lastPasswordChange))}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit(onSubmit)} className="max-w-md space-y-4">
          <div className="space-y-2">
            <Label htmlFor="current-password">Current password</Label>
            <PasswordInput
              id="current-password"
              autoComplete="current-password"
              {...register("currentPassword")}
            />
            {errors.currentPassword ? (
              <p className="text-xs text-destructive">
                {errors.currentPassword.message}
              </p>
            ) : null}
          </div>
          <div className="space-y-2">
            <Label htmlFor="new-password">New password</Label>
            <PasswordInput
              id="new-password"
              autoComplete="new-password"
              {...register("newPassword")}
            />
            {errors.newPassword ? (
              <p className="text-xs text-destructive">
                {errors.newPassword.message}
              </p>
            ) : null}
            <PasswordStrength password={newPassword} />
          </div>
          <div className="space-y-2">
            <Label htmlFor="confirm-password">Confirm new password</Label>
            <PasswordInput
              id="confirm-password"
              autoComplete="new-password"
              {...register("confirmPassword")}
            />
            {errors.confirmPassword ? (
              <p className="text-xs text-destructive">
                {errors.confirmPassword.message}
              </p>
            ) : null}
          </div>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Updating..." : "Update password"}
          </Button>
        </form>

        <div className="mt-6 flex max-w-2xl flex-col gap-3 border-t border-border pt-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <h3 className="text-sm font-medium">Password recovery</h3>
            <p className="text-sm text-muted-foreground">
              Email a secure reset link to {user.email}.
            </p>
          </div>
          <Button
            type="button"
            variant="outline"
            disabled={isSendingReset}
            onClick={handleSendResetEmail}
          >
            {isSendingReset ? "Sending..." : "Send reset email"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
