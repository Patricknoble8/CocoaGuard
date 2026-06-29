"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect } from "react";
import { useForm, Controller } from "react-hook-form";
import { toast } from "sonner";

import { useAuth } from "@/hooks/use-auth";
import {
  notificationsFormSchema,
  type NotificationsFormValues,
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
import { Switch } from "@/components/ui/switch";

const NOTIFICATION_OPTIONS: {
  key: keyof NotificationsFormValues;
  label: string;
  description: string;
}[] = [
  {
    key: "email",
    label: "Email notifications",
    description: "Receive summaries and alerts by email.",
  },
  {
    key: "diseaseAlerts",
    label: "Disease detection alerts",
    description: "Get notified when a disease is detected on a scan.",
  },
  {
    key: "predictionReports",
    label: "Prediction reports",
    description: "Weekly reports of your prediction history.",
  },
  {
    key: "systemUpdates",
    label: "System updates",
    description: "News about CocoaGuard features and maintenance.",
  },
  {
    key: "sms",
    label: "SMS notifications",
    description: "Critical alerts sent to your mobile phone.",
  },
];

export function NotificationsTabForm() {
  const { user, updateNotifications } = useAuth();

  const form = useForm<NotificationsFormValues>({
    resolver: zodResolver(notificationsFormSchema),
    defaultValues: {
      email: true,
      diseaseAlerts: true,
      predictionReports: true,
      systemUpdates: false,
      sms: false,
    },
  });

  useEffect(() => {
    if (!user) return;
    form.reset(user.notifications);
  }, [user, form]);

  async function onSubmit(values: NotificationsFormValues) {
    const result = await updateNotifications(values);
    if (result.error) {
      toast.error(result.error);
      return;
    }
    toast.success("Notification preferences saved.");
  }

  const { control, handleSubmit, formState: { isSubmitting } } = form;

  if (!user) return null;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Notifications</CardTitle>
        <CardDescription>
          Choose how you want to be notified about scans and updates.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
          <ul className="divide-y divide-border">
            {NOTIFICATION_OPTIONS.map(({ key, label, description }) => (
              <li
                key={key}
                className="flex items-center justify-between gap-4 py-4 first:pt-0 last:pb-0"
              >
                <div className="space-y-0.5">
                  <Label htmlFor={key} className="text-sm font-medium">
                    {label}
                  </Label>
                  <p className="text-xs text-muted-foreground">{description}</p>
                </div>
                <Controller
                  name={key}
                  control={control}
                  render={({ field }) => (
                    <Switch
                      id={key}
                      checked={field.value}
                      onCheckedChange={field.onChange}
                    />
                  )}
                />
              </li>
            ))}
          </ul>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Saving…" : "Save preferences"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
