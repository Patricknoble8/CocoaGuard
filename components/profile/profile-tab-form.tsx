"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect, useMemo } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

import { ProfilePictureUpload } from "@/components/profile/profile-picture-upload";
import { useAuth } from "@/hooks/use-auth";
import {
  profileFormSchema,
  type ProfileFormValues,
} from "@/lib/validations/profile-schemas";
import { GHANA_REGIONS, getDistrictsForRegion } from "@/types/profile";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

type ProfileTabFormProps = {
  avatarPreview: string | null;
  onAvatarPreviewChange: (url: string | null) => void;
};

export function ProfileTabForm({
  avatarPreview,
  onAvatarPreviewChange,
}: ProfileTabFormProps) {
  const { user, updateProfile } = useAuth();

  const form = useForm<ProfileFormValues>({
    resolver: zodResolver(profileFormSchema),
    defaultValues: {
      name: "",
      email: "",
      phone: "",
      region: "",
      district: "",
    },
  });
  const selectedRegion = useWatch({
    control: form.control,
    name: "region",
  });
  const selectedDistrict = useWatch({
    control: form.control,
    name: "district",
  });
  const districtOptions = useMemo(() => {
    const options = [...getDistrictsForRegion(selectedRegion)];
    if (selectedDistrict && !options.includes(selectedDistrict)) {
      return [selectedDistrict, ...options];
    }
    return options;
  }, [selectedDistrict, selectedRegion]);

  useEffect(() => {
    if (!user) return;
    form.reset({
      name: user.name,
      email: user.email,
      phone: user.phone,
      region: user.region,
      district: user.district,
    });
    onAvatarPreviewChange(user.avatarUrl);
  }, [user, form, onAvatarPreviewChange]);

  async function onSubmit(values: ProfileFormValues) {
    const result = await updateProfile(values);
    if (result.error) {
      toast.error(result.error);
      return;
    }
    toast.success("Profile saved successfully.");
  }

  function handleCancel() {
    if (!user) return;
    form.reset({
      name: user.name,
      email: user.email,
      phone: user.phone,
      region: user.region,
      district: user.district,
    });
    onAvatarPreviewChange(user.avatarUrl);
    toast.message("Changes discarded.");
  }

  function handleRegionChange(value: string | null) {
    const nextRegion = value ?? "";
    setValue("region", nextRegion, {
      shouldDirty: true,
      shouldValidate: true,
    });
    setValue("district", "", {
      shouldDirty: true,
      shouldValidate: true,
    });
  }

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
    setValue,
  } = form;

  if (!user) return null;

  return (
    <div className="space-y-6">
      <ProfilePictureUpload
        previewUrl={avatarPreview}
        onPreviewChange={onAvatarPreviewChange}
        isSaving={isSubmitting}
      />

      <Card>
        <CardHeader>
          <CardTitle>Personal information</CardTitle>
          <CardDescription>
            Update your contact details and location.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2 sm:col-span-2">
                <Label htmlFor="name">Full name</Label>
                <Input id="name" {...register("name")} aria-invalid={!!errors.name} />
                {errors.name ? (
                  <p className="text-xs text-destructive">{errors.name.message}</p>
                ) : null}
              </div>
              <div className="space-y-2">
                <Label htmlFor="email">Email address</Label>
                <Input
                  id="email"
                  type="email"
                  {...register("email")}
                  aria-invalid={!!errors.email}
                />
                {errors.email ? (
                  <p className="text-xs text-destructive">{errors.email.message}</p>
                ) : null}
              </div>
              <div className="space-y-2">
                <Label htmlFor="phone">Phone number</Label>
                <Input
                  id="phone"
                  {...register("phone")}
                  placeholder="+233 24 000 0000"
                  aria-invalid={!!errors.phone}
                />
                {errors.phone ? (
                  <p className="text-xs text-destructive">{errors.phone.message}</p>
                ) : null}
              </div>
              <div className="space-y-2">
                <Label htmlFor="region">Region</Label>
                <Select
                  value={selectedRegion}
                  onValueChange={handleRegionChange}
                >
                  <SelectTrigger
                    id="region"
                    className="w-full"
                    aria-invalid={!!errors.region}
                  >
                    <SelectValue placeholder="Select region" />
                  </SelectTrigger>
                  <SelectContent>
                    {GHANA_REGIONS.map((region) => (
                      <SelectItem key={region} value={region}>
                        {region}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {errors.region ? (
                  <p className="text-xs text-destructive">{errors.region.message}</p>
                ) : null}
              </div>
              <div className="space-y-2">
                <Label htmlFor="district">District</Label>
                <Select
                  value={selectedDistrict}
                  onValueChange={(value) =>
                    setValue("district", value ?? "", {
                      shouldDirty: true,
                      shouldValidate: true,
                    })
                  }
                  disabled={!selectedRegion || districtOptions.length === 0}
                >
                  <SelectTrigger
                    id="district"
                    className="w-full"
                    aria-invalid={!!errors.district}
                  >
                    <SelectValue
                      placeholder={
                        selectedRegion ? "Select district" : "Select region first"
                      }
                    />
                  </SelectTrigger>
                  <SelectContent>
                    {districtOptions.map((district) => (
                      <SelectItem key={district} value={district}>
                        {district}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {errors.district ? (
                  <p className="text-xs text-destructive">
                    {errors.district.message}
                  </p>
                ) : null}
              </div>
            </div>

            <div className="flex flex-wrap gap-3 pt-2">
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? "Saving…" : "Save changes"}
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={isSubmitting}
                onClick={handleCancel}
              >
                Cancel
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
