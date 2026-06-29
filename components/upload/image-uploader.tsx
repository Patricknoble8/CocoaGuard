"use client";

import Image from "next/image";
import { Camera, ImagePlus, Upload, X } from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp", "image/heic"];
const MAX_SIZE_MB = 10;

type ImageUploaderProps = {
  previewUrl: string | null;
  disabled?: boolean;
  onImageSelect: (file: File) => void;
  onClear: () => void;
};

export function ImageUploader({
  previewUrl,
  disabled,
  onImageSelect,
  onClear,
}: ImageUploaderProps) {
  const inputId = useId();
  const cameraInputId = useId();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const cameraStreamRef = useRef<MediaStream | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isCameraOpen, setIsCameraOpen] = useState(false);
  const [isCameraStarting, setIsCameraStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const stopCameraStream = useCallback(() => {
    cameraStreamRef.current?.getTracks().forEach((track) => track.stop());
    cameraStreamRef.current = null;
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
  }, []);

  const validateAndSelect = useCallback(
    (file: File | undefined) => {
      if (!file) return;
      setError(null);

      if (!ACCEPTED_TYPES.includes(file.type)) {
        setError("Please upload a JPEG, PNG, or WebP image.");
        return;
      }

      if (file.size > MAX_SIZE_MB * 1024 * 1024) {
        setError(`Image must be smaller than ${MAX_SIZE_MB}MB.`);
        return;
      }

      stopCameraStream();
      setIsCameraOpen(false);
      setIsCameraStarting(false);
      onImageSelect(file);
    },
    [onImageSelect, stopCameraStream],
  );

  const openCamera = useCallback(() => {
    if (disabled) return;
    setError(null);

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices?.getUserMedia
    ) {
      cameraInputRef.current?.click();
      return;
    }

    setIsCameraOpen(true);
  }, [disabled]);

  const closeCamera = useCallback(() => {
    stopCameraStream();
    setIsCameraOpen(false);
    setIsCameraStarting(false);
  }, [stopCameraStream]);

  const capturePhoto = useCallback(() => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || video.readyState < video.HAVE_CURRENT_DATA) {
      setError("Camera is not ready yet.");
      return;
    }

    const width = video.videoWidth || 1280;
    const height = video.videoHeight || 720;
    canvas.width = width;
    canvas.height = height;

    const context = canvas.getContext("2d");
    if (!context) {
      setError("Camera capture is unavailable.");
      return;
    }

    context.drawImage(video, 0, 0, width, height);
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          setError("Camera capture failed.");
          return;
        }

        const timestamp = new Date().toISOString().replace(/[:.]/g, "-");
        validateAndSelect(
          new File([blob], `cocoa-leaf-photo-${timestamp}.jpg`, {
            type: "image/jpeg",
          }),
        );
      },
      "image/jpeg",
      0.92,
    );
  }, [validateAndSelect]);

  useEffect(() => {
    if (!isCameraOpen) return;

    let isCancelled = false;

    async function startCamera() {
      setIsCameraStarting(true);
      stopCameraStream();

      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: false,
          video: {
            facingMode: { ideal: "environment" },
            width: { ideal: 1280 },
            height: { ideal: 720 },
          },
        });

        if (isCancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }

        cameraStreamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play().catch(() => undefined);
        }
      } catch {
        if (!isCancelled) {
          setIsCameraOpen(false);
          setError("Camera unavailable. Allow camera access or choose a photo.");
          cameraInputRef.current?.click();
        }
      } finally {
        if (!isCancelled) {
          setIsCameraStarting(false);
        }
      }
    }

    void startCamera();

    return () => {
      isCancelled = true;
      stopCameraStream();
    };
  }, [isCameraOpen, stopCameraStream]);

  useEffect(() => {
    return () => stopCameraStream();
  }, [stopCameraStream]);

  const handleDrop = useCallback(
    (event: React.DragEvent<HTMLDivElement>) => {
      event.preventDefault();
      setIsDragging(false);
      if (disabled) return;
      validateAndSelect(event.dataTransfer.files[0]);
    },
    [disabled, validateAndSelect],
  );

  if (previewUrl) {
    return (
      <div className="relative overflow-hidden rounded-xl border border-border bg-muted/30">
        <div className="relative aspect-[4/3] w-full sm:aspect-[16/10]">
          <Image
            src={previewUrl}
            alt="Uploaded cocoa leaf preview"
            fill
            className="object-contain p-2"
            unoptimized
          />
        </div>
        <Button
          type="button"
          variant="secondary"
          size="icon-sm"
          className="absolute top-3 right-3 shadow-sm"
          onClick={onClear}
          disabled={disabled}
          aria-label="Remove image"
        >
          <X className="size-4" />
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div
        role="button"
        tabIndex={disabled ? -1 : 0}
        onKeyDown={(event) => {
          if (disabled) return;
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            fileInputRef.current?.click();
          }
        }}
        onDragEnter={(event) => {
          event.preventDefault();
          if (!disabled) setIsDragging(true);
        }}
        onDragOver={(event) => {
          event.preventDefault();
          if (!disabled) setIsDragging(true);
        }}
        onDragLeave={(event) => {
          event.preventDefault();
          setIsDragging(false);
        }}
        onDrop={handleDrop}
        onClick={() => !disabled && fileInputRef.current?.click()}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-12 text-center transition-colors",
          isDragging
            ? "border-primary bg-primary/5"
            : "border-border bg-muted/20 hover:border-primary/40 hover:bg-primary/5",
          disabled && "pointer-events-none opacity-60",
        )}
      >
        <span className="flex size-14 items-center justify-center rounded-full bg-primary/10 text-primary">
          <Upload className="size-7" aria-hidden />
        </span>
        <p className="mt-4 text-base font-medium text-foreground">
          Drag and drop your cocoa leaf image
        </p>
        <p className="mt-1 max-w-sm text-sm text-muted-foreground">
          or click to browse — JPEG, PNG, WebP up to {MAX_SIZE_MB}MB
        </p>
      </div>

      <div className="flex flex-col gap-2 sm:flex-row">
        <Button
          type="button"
          variant="outline"
          className="flex-1 gap-2"
          disabled={disabled}
          onClick={() => fileInputRef.current?.click()}
        >
          <ImagePlus className="size-4" aria-hidden />
          Choose from gallery
        </Button>
        <Button
          type="button"
          variant="outline"
          className="flex-1 gap-2"
          disabled={disabled}
          onClick={openCamera}
        >
          <Camera className="size-4" aria-hidden />
          Take photo
        </Button>
      </div>

      {isCameraOpen ? (
        <div className="space-y-3 rounded-xl border border-border bg-muted/20 p-3">
          <div className="relative overflow-hidden rounded-lg bg-black">
            <video
              ref={videoRef}
              className="aspect-[4/3] w-full object-contain"
              autoPlay
              muted
              playsInline
            />
            {isCameraStarting ? (
              <div className="absolute inset-0 flex items-center justify-center bg-black/60 text-sm font-medium text-white">
                Starting camera...
              </div>
            ) : null}
          </div>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Button
              type="button"
              className="flex-1 gap-2"
              disabled={disabled || isCameraStarting}
              onClick={capturePhoto}
            >
              <Camera className="size-4" aria-hidden />
              Capture photo
            </Button>
            <Button
              type="button"
              variant="outline"
              className="flex-1"
              onClick={closeCamera}
              disabled={disabled}
            >
              Close camera
            </Button>
          </div>
        </div>
      ) : null}

      <input
        ref={fileInputRef}
        id={inputId}
        type="file"
        accept={ACCEPTED_TYPES.join(",")}
        className="sr-only"
        disabled={disabled}
        onChange={(event) => {
          validateAndSelect(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
      <input
        ref={cameraInputRef}
        id={cameraInputId}
        type="file"
        accept="image/*"
        capture="environment"
        className="sr-only"
        disabled={disabled}
        onChange={(event) => {
          validateAndSelect(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
      <canvas ref={canvasRef} className="hidden" />

      {error ? (
        <p className="text-sm text-destructive" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}
