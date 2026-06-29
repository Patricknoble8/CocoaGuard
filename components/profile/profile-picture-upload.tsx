"use client";

import Image from "next/image";
import { Camera, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { useAuth } from "@/hooks/use-auth";
import { getUserInitials } from "@/lib/user-utils";
import { validateProfileImage } from "@/lib/validations/profile-schemas";
import { USER_ROLE_LABELS } from "@/types/profile";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

type ProfilePictureUploadProps = {
  previewUrl: string | null;
  onPreviewChange: (url: string | null) => void;
  isSaving?: boolean;
};

export function ProfilePictureUpload({
  previewUrl,
  onPreviewChange,
  isSaving,
}: ProfilePictureUploadProps) {
  const { user, updateAvatar } = useAuth();
  const inputRef = useRef<HTMLInputElement>(null);
  const [pendingFile, setPendingFile] = useState<File | null>(null);

  if (!user) return null;

  const displayUrl = previewUrl ?? user.avatarUrl;
  const initials = getUserInitials(user.name);

  function handleFileSelect(file: File | undefined) {
    if (!file) return;
    const error = validateProfileImage(file);
    if (error) {
      toast.error(error);
      return;
    }
    setPendingFile(file);
    onPreviewChange(URL.createObjectURL(file));
  }

  async function handleSaveImage() {
    if (!pendingFile) {
      toast.message("Select an image first.");
      return;
    }
    const result = await updateAvatar(pendingFile);
    if (result.error) {
      toast.error(result.error);
      return;
    }
    setPendingFile(null);
    toast.success("Profile picture updated.");
  }

  async function handleRemove() {
    const result = await updateAvatar(null);
    if (result.error) {
      toast.error(result.error);
      return;
    }
    setPendingFile(null);
    onPreviewChange(null);
    if (inputRef.current) inputRef.current.value = "";
    toast.success("Profile picture removed.");
  }

  function handleCancelPreview() {
    setPendingFile(null);
    onPreviewChange(user?.avatarUrl ?? null);
    if (inputRef.current) inputRef.current.value = "";
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Profile</CardTitle>
        <CardDescription>Your public identity on CocoaGuard.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col items-center gap-4 sm:flex-row sm:items-start">
        <div className="relative size-[120px] shrink-0 overflow-hidden rounded-full border-2 border-border bg-muted">
          {displayUrl ? (
            <Image
              src={displayUrl}
              alt={user.name}
              fill
              className="object-cover"
              unoptimized
            />
          ) : (
            <Avatar className="size-full rounded-none">
              <AvatarFallback className="rounded-none bg-primary/15 text-2xl font-semibold text-primary">
                {initials}
              </AvatarFallback>
            </Avatar>
          )}
        </div>

        <div className="flex flex-1 flex-col items-center gap-2 text-center sm:items-start sm:text-left">
          <h2 className="text-xl font-semibold text-foreground">{user.name}</h2>
          <p className="text-sm text-muted-foreground">{user.email}</p>
          <Badge variant="secondary">{USER_ROLE_LABELS[user.role]}</Badge>

          <input
            ref={inputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="sr-only"
            onChange={(e) => handleFileSelect(e.target.files?.[0])}
          />

          <div className="mt-2 flex flex-wrap justify-center gap-2 sm:justify-start">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              disabled={isSaving}
              onClick={() => inputRef.current?.click()}
            >
              <Upload className="size-4" aria-hidden />
              Upload photo
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              disabled={isSaving || !displayUrl}
              onClick={() => inputRef.current?.click()}
            >
              <Camera className="size-4" aria-hidden />
              Change
            </Button>
            {pendingFile ? (
              <>
                <Button
                  type="button"
                  size="sm"
                  disabled={isSaving}
                  onClick={handleSaveImage}
                >
                  Save image
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={handleCancelPreview}
                >
                  Cancel
                </Button>
              </>
            ) : null}
            {user.avatarUrl || displayUrl ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="gap-1.5 text-destructive"
                disabled={isSaving}
                onClick={handleRemove}
              >
                <Trash2 className="size-4" aria-hidden />
                Remove
              </Button>
            ) : null}
          </div>
          <p className="text-xs text-muted-foreground">
            JPG, PNG, or WEBP. Max 5MB. Preview before saving.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
