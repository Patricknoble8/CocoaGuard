"use client";

import { useState } from "react";

import { Logo } from "@/components/brand/logo";
import { RequireAuth } from "@/components/auth/require-auth";
import { AccountStatsCards } from "@/components/profile/account-stats-cards";
import { ActivityTabTable } from "@/components/profile/activity-tab-table";
import { DangerZone } from "@/components/profile/danger-zone";
import { FarmTabForm } from "@/components/profile/farm-tab-form";
import { NotificationsTabForm } from "@/components/profile/notifications-tab-form";
import { ProfileTabForm } from "@/components/profile/profile-tab-form";
import { SecurityTabForm } from "@/components/profile/security-tab-form";
import { PageHeader } from "@/components/layout/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAuth } from "@/hooks/use-auth";

export function ProfileSettingsPage() {
  const { user } = useAuth();
  const [avatarPreview, setAvatarPreview] = useState<string | null>(null);

  return (
    <RequireAuth>
      <div className="space-y-8">
        <div className="flex justify-center sm:justify-start">
          <Logo size="md" />
        </div>
        <PageHeader
          title="Profile settings"
          description={
            user
              ? `Manage your CocoaGuard account, ${user.name}.`
              : "Manage your account and preferences."
          }
        />

        <AccountStatsCards />

        <Tabs defaultValue="profile" className="space-y-6">
          <TabsList className="flex h-auto w-full flex-wrap justify-start gap-1">
            <TabsTrigger value="profile">Profile</TabsTrigger>
            <TabsTrigger value="farm">Farm information</TabsTrigger>
            <TabsTrigger value="security">Security</TabsTrigger>
            <TabsTrigger value="notifications">Notifications</TabsTrigger>
            <TabsTrigger value="activity">Activity</TabsTrigger>
          </TabsList>

          <TabsContent value="profile">
            <ProfileTabForm
              avatarPreview={avatarPreview}
              onAvatarPreviewChange={setAvatarPreview}
            />
          </TabsContent>
          <TabsContent value="farm">
            <FarmTabForm />
          </TabsContent>
          <TabsContent value="security">
            <SecurityTabForm />
          </TabsContent>
          <TabsContent value="notifications">
            <NotificationsTabForm />
          </TabsContent>
          <TabsContent value="activity">
            <ActivityTabTable />
          </TabsContent>
        </Tabs>

        <DangerZone />
      </div>
    </RequireAuth>
  );
}
