"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { clearAuthToken } from "@/lib/token-storage";
import {
  changeUserPassword,
  deactivateUserAccount,
  deleteUserAccount,
  fetchCurrentUser,
  fetchUserActivities,
  logUserActivity,
  observeAuthSession,
  registerUser,
  sendAccountPasswordReset,
  signInWithCredentials,
  signInWithGoogle as signInWithGoogleAccount,
  signOutUser,
  updateUserAvatar,
  updateUserFarm,
  updateUserNotifications,
  updateUserProfile,
} from "@/services/auth-api";
import type {
  ChangePasswordInput,
  SignInInput,
  SignUpInput,
  UpdateFarmInput,
  UpdateProfileInput,
  User,
} from "@/types/auth";
import type {
  ActivityLogEntry,
  NotificationPreferences,
} from "@/types/profile";

type AuthContextValue = {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  authError: string | null;
  activities: ActivityLogEntry[];
  refreshUser: () => Promise<void>;
  signIn: (input: SignInInput) => Promise<{ error?: string }>;
  signInWithGoogle: () => Promise<{ error?: string }>;
  signUp: (input: SignUpInput) => Promise<{ error?: string }>;
  sendPasswordReset: (email: string) => Promise<{ error?: string }>;
  signOut: () => Promise<void>;
  updateProfile: (input: UpdateProfileInput) => Promise<{ error?: string }>;
  updateFarm: (input: UpdateFarmInput) => Promise<{ error?: string }>;
  updateNotifications: (
    input: NotificationPreferences,
  ) => Promise<{ error?: string }>;
  updateAvatar: (file: File | null) => Promise<{ error?: string }>;
  changePassword: (input: ChangePasswordInput) => Promise<{ error?: string }>;
  deactivateAccount: () => Promise<{ error?: string }>;
  deleteAccount: () => Promise<{ error?: string }>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

async function loadActivities(): Promise<ActivityLogEntry[]> {
  try {
    return await fetchUserActivities();
  } catch {
    return [];
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [activities, setActivities] = useState<ActivityLogEntry[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [authError, setAuthError] = useState<string | null>(null);

  const refreshUser = useCallback(async () => {
    try {
      const session = await fetchCurrentUser();
      setUser(session);
      setAuthError(null);
      if (session) {
        setActivities(await loadActivities());
      } else {
        setActivities([]);
      }
    } catch (error) {
      clearAuthToken();
      setUser(null);
      setActivities([]);
      setAuthError(
        error instanceof Error
          ? error.message
          : "Could not verify the local account session.",
      );
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    const unsubscribe = observeAuthSession(async () => {
      setIsLoading(true);
      await refreshUser();
      if (!cancelled) {
        setIsLoading(false);
      }
    });

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [refreshUser]);

  const signIn = useCallback(async (input: SignInInput) => {
    setAuthError(null);
    const result = await signInWithCredentials(input);
    if ("error" in result) {
      return { error: result.error };
    }
    setUser(result.user);
    setAuthError(null);
    setActivities(await loadActivities());
    return {};
  }, []);

  const signInWithGoogle = useCallback(async () => {
    setAuthError(null);
    const result = await signInWithGoogleAccount();
    if ("error" in result) {
      return { error: result.error };
    }
    setUser(result.user);
    setAuthError(null);
    setActivities(await loadActivities());
    return {};
  }, []);

  const signUp = useCallback(async (input: SignUpInput) => {
    setAuthError(null);
    const result = await registerUser(input);
    if ("error" in result) {
      return { error: result.error };
    }
    setUser(result.user);
    setAuthError(null);
    setActivities(await loadActivities());
    return {};
  }, []);

  const sendPasswordReset = useCallback(async (email: string) => {
    return sendAccountPasswordReset(email);
  }, []);

  const signOut = useCallback(async () => {
    await signOutUser();
    setUser(null);
    setActivities([]);
    setAuthError(null);
  }, []);

  const updateProfile = useCallback(
    async (input: UpdateProfileInput) => {
      if (!user) return { error: "Not signed in." };
      const result = await updateUserProfile(input);
      if ("error" in result) return { error: result.error };
      setUser(result.user);
      setActivities(await loadActivities());
      return {};
    },
    [user],
  );

  const updateFarm = useCallback(
    async (input: UpdateFarmInput) => {
      if (!user) return { error: "Not signed in." };
      const result = await updateUserFarm(input);
      if ("error" in result) return { error: result.error };
      setUser(result.user);
      setActivities(await loadActivities());
      return {};
    },
    [user],
  );

  const updateNotifications = useCallback(
    async (input: NotificationPreferences) => {
      if (!user) return { error: "Not signed in." };
      const result = await updateUserNotifications(input);
      if ("error" in result) return { error: result.error };
      setUser(result.user);
      setActivities(await loadActivities());
      return {};
    },
    [user],
  );

  const updateAvatar = useCallback(
    async (file: File | null) => {
      if (!user) return { error: "Not signed in." };
      const result = await updateUserAvatar(file);
      if ("error" in result) return { error: result.error };
      setUser(result.user);
      setActivities(await loadActivities());
      return {};
    },
    [user],
  );

  const changePassword = useCallback(
    async (input: ChangePasswordInput) => {
      if (!user) return { error: "Not signed in." };
      const result = await changeUserPassword(input);
      if ("error" in result) return { error: result.error };
      setUser(result.user);
      setActivities(await loadActivities());
      return {};
    },
    [user],
  );

  const deactivateAccount = useCallback(async () => {
    if (!user) return { error: "Not signed in." };
    const result = await deactivateUserAccount();
    if (result.error) return result;
    setUser(null);
    setActivities([]);
    return {};
  }, [user]);

  const deleteAccount = useCallback(async () => {
    if (!user) return { error: "Not signed in." };
    const result = await deleteUserAccount();
    if (result.error) return result;
    setUser(null);
    setActivities([]);
    return {};
  }, [user]);

  const value = useMemo(
    () => ({
      user,
      isLoading,
      isAuthenticated: Boolean(user),
      authError,
      activities,
      refreshUser,
      signIn,
      signInWithGoogle,
      signUp,
      sendPasswordReset,
      signOut,
      updateProfile,
      updateFarm,
      updateNotifications,
      updateAvatar,
      changePassword,
      deactivateAccount,
      deleteAccount,
    }),
    [
      user,
      isLoading,
      authError,
      activities,
      refreshUser,
      signIn,
      signInWithGoogle,
      signUp,
      sendPasswordReset,
      signOut,
      updateProfile,
      updateFarm,
      updateNotifications,
      updateAvatar,
      changePassword,
      deactivateAccount,
      deleteAccount,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider.");
  }
  return context;
}

export { logUserActivity };
