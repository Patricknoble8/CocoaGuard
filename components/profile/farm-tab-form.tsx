"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect } from "react";
import { useForm, Controller } from "react-hook-form";
import { toast } from "sonner";

import { useAuth } from "@/hooks/use-auth";
import {
  farmFormSchema,
  type FarmFormValues,
} from "@/lib/validations/profile-schemas";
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
import { Textarea } from "@/components/ui/textarea";

export function FarmTabForm() {
  const { user, updateFarm } = useAuth();

  const form = useForm<FarmFormValues>({
    resolver: zodResolver(farmFormSchema),
    defaultValues: {
      name: "",
      size: 0,
      sizeUnit: "acres",
      treeCount: 0,
      location: "",
      gpsCoordinates: "",
    },
  });

  useEffect(() => {
    if (!user) return;
    form.reset({
      name: user.farm.name,
      size: user.farm.size,
      sizeUnit: user.farm.sizeUnit,
      treeCount: user.farm.treeCount,
      location: user.farm.location,
      gpsCoordinates: user.farm.gpsCoordinates,
    });
  }, [user, form]);

  async function onSubmit(values: FarmFormValues) {
    const result = await updateFarm({
      ...values,
      gpsCoordinates: values.gpsCoordinates ?? "",
    });
    if (result.error) {
      toast.error(result.error);
      return;
    }
    toast.success("Farm information saved.");
  }

  const {
    register,
    handleSubmit,
    control,
    formState: { errors, isSubmitting },
  } = form;

  if (!user) return null;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Farm information</CardTitle>
        <CardDescription>
          Keep your cocoa farm details accurate for better field insights.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2 sm:col-span-2">
              <Label htmlFor="farm-name">Farm name</Label>
              <Input id="farm-name" {...register("name")} />
              {errors.name ? (
                <p className="text-xs text-destructive">{errors.name.message}</p>
              ) : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="farm-size">Farm size</Label>
              <Input
                id="farm-size"
                type="number"
                step="0.1"
                min="0"
                {...register("size", { valueAsNumber: true })}
              />
              {errors.size ? (
                <p className="text-xs text-destructive">{errors.size.message}</p>
              ) : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="size-unit">Unit</Label>
              <Controller
                name="sizeUnit"
                control={control}
                render={({ field }) => (
                  <Select value={field.value} onValueChange={field.onChange}>
                    <SelectTrigger id="size-unit" className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="acres">Acres</SelectItem>
                      <SelectItem value="hectares">Hectares</SelectItem>
                    </SelectContent>
                  </Select>
                )}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="tree-count">Number of cocoa trees</Label>
              <Input
                id="tree-count"
                type="number"
                min="0"
                {...register("treeCount", { valueAsNumber: true })}
              />
              {errors.treeCount ? (
                <p className="text-xs text-destructive">
                  {errors.treeCount.message}
                </p>
              ) : null}
            </div>
            <div className="space-y-2">
              <Label htmlFor="farm-location">Farm location</Label>
              <Input id="farm-location" {...register("location")} />
              {errors.location ? (
                <p className="text-xs text-destructive">
                  {errors.location.message}
                </p>
              ) : null}
            </div>
            <div className="space-y-2 sm:col-span-2">
              <Label htmlFor="gps">GPS coordinates (optional)</Label>
              <Textarea
                id="gps"
                rows={2}
                placeholder="e.g. 6.3498, -2.8731"
                {...register("gpsCoordinates")}
              />
            </div>
          </div>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Saving…" : "Save farm information"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
