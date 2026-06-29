import type {
  FarmInfo,
  NotificationPreferences,
  UserProfile,
  UserRole,
} from "@/types/profile";

export type User = UserProfile;

export type StoredUser = UserProfile & {
  passwordHash: string;
};

export type AuthState = {
  user: User | null;
  isLoading: boolean;
};

export type SignInInput = {
  email: string;
  password: string;
};

export type SignUpInput = {
  name: string;
  email: string;
  password: string;
  farmName?: string;
  region?: string;
};

export type UpdateProfileInput = {
  name: string;
  email: string;
  phone: string;
  region: string;
  district: string;
};

export type UpdateFarmInput = FarmInfo;

export type ChangePasswordInput = {
  currentPassword: string;
  newPassword: string;
};

export type { UserRole, FarmInfo, NotificationPreferences };
