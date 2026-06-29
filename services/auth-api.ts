import {
  createUserWithEmailAndPassword,
  EmailAuthProvider,
  GoogleAuthProvider,
  reauthenticateWithCredential,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut as signOutFirebase,
  updatePassword as updateFirebasePassword,
  updateProfile as updateFirebaseProfile,
} from "firebase/auth";

import { API_ENDPOINTS } from "@/lib/api-config";
import { apiClient } from "@/lib/api-client";
import { ApiError } from "@/lib/api-errors";
import {
  firebaseAuth,
  getCurrentFirebaseIdToken,
  hasFirebaseConfig,
  observeFirebaseIdToken,
} from "@/lib/firebase-client";
import { clearAuthToken, getAuthToken, setAuthToken } from "@/lib/token-storage";
import type {
  ChangePasswordInput,
  SignInInput,
  SignUpInput,
  UpdateFarmInput,
  UpdateProfileInput,
  User,
} from "@/types/auth";
import type { AuthTokenResponse } from "@/types/api";
import type { ActivityLogEntry, NotificationPreferences } from "@/types/profile";

const firebaseReady = hasFirebaseConfig && Boolean(firebaseAuth);

type AuthOperationResult = { user: User } | { error: string };

function firebaseErrorCode(error: unknown): string {
  return typeof error === "object" && error && "code" in error
    ? String((error as { code?: unknown }).code)
    : "";
}

function extractToken(data: AuthTokenResponse): string {
  const token = data.token ?? data.accessToken;
  if (!token) {
    throw new Error("Authentication response did not include a token.");
  }
  return token;
}

function persistLocalSession(data: AuthTokenResponse): User {
  const token = extractToken(data);
  setAuthToken(token);
  return data.user;
}

function firebaseErrorMessage(error: unknown, fallback: string): string {
  const code = firebaseErrorCode(error);

  const messages: Record<string, string> = {
    "auth/account-exists-with-different-credential":
      "Use the sign-in method already linked to this email address.",
    "auth/email-already-in-use": "An account with this email already exists.",
    "auth/invalid-credential": "Invalid email or password.",
    "auth/invalid-email": "Enter a valid email address.",
    "auth/network-request-failed":
      "Could not reach Firebase. Check your internet connection and try again.",
    "auth/operation-not-allowed":
      "This sign-in method is not enabled in Firebase.",
    "auth/popup-blocked":
      "Your browser blocked the Google sign-in window. Allow pop-ups and try again.",
    "auth/popup-closed-by-user": "Google sign-in was cancelled.",
    "auth/requires-recent-login":
      "Please sign out, sign in again, and repeat this action.",
    "auth/too-many-requests":
      "Too many attempts. Wait a moment and try again.",
    "auth/unauthorized-domain":
      "This domain is not authorized for Firebase authentication.",
    "auth/user-disabled": "This account has been disabled.",
    "auth/user-not-found": "Invalid email or password.",
    "auth/weak-password": "Choose a stronger password.",
    "auth/wrong-password": "Invalid email or password.",
  };

  return messages[code] ?? (error instanceof Error ? error.message : fallback);
}

function buildGoogleProvider(): GoogleAuthProvider {
  const provider = new GoogleAuthProvider();
  provider.setCustomParameters({ prompt: "select_account" });
  return provider;
}

async function persistFirebaseSession(forceRefresh = false): Promise<string | null> {
  const token = await getCurrentFirebaseIdToken(forceRefresh);
  if (token) {
    setAuthToken(token);
  }
  return token;
}

async function fetchBackendCurrentUser(): Promise<User | null> {
  try {
    return await apiClient.get<User>(API_ENDPOINTS.auth.me);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return null;
    }
    throw error;
  }
}

export function observeAuthSession(
  callback: () => void | Promise<void>,
): () => void {
  if (!firebaseReady) {
    void callback();
    return () => undefined;
  }

  return observeFirebaseIdToken(async (firebaseUser) => {
    if (firebaseUser) {
      const token = await firebaseUser.getIdToken();
      setAuthToken(token);
    } else {
      clearAuthToken();
    }

    await callback();
  });
}

export async function fetchCurrentUser(): Promise<User | null> {
  if (firebaseReady) {
    const token = await persistFirebaseSession();
    if (!token) {
      clearAuthToken();
      return null;
    }
    return fetchBackendCurrentUser();
  }

  if (!getAuthToken()) {
    return null;
  }

  return fetchBackendCurrentUser();
}

export async function signInWithCredentials(
  input: SignInInput,
): Promise<AuthOperationResult> {
  if (firebaseReady && firebaseAuth) {
    try {
      await signInWithEmailAndPassword(
        firebaseAuth,
        input.email.trim(),
        input.password,
      );
      await persistFirebaseSession(true);
      const user = await fetchBackendCurrentUser();
      if (!user) {
        await signOutFirebase(firebaseAuth);
        clearAuthToken();
        return { error: "This Firebase account is not active in CocoaGuard." };
      }
      return { user };
    } catch (error) {
      clearAuthToken();
      return { error: firebaseErrorMessage(error, "Sign in failed.") };
    }
  }

  try {
    const data = await apiClient.post<AuthTokenResponse>(
      API_ENDPOINTS.auth.login,
      {
        email: input.email.trim(),
        password: input.password,
      },
      { auth: false },
    );
    return { user: persistLocalSession(data) };
  } catch (error) {
    return {
      error: error instanceof Error ? error.message : "Sign in failed.",
    };
  }
}

export async function signInWithGoogle(): Promise<AuthOperationResult> {
  if (!firebaseReady || !firebaseAuth) {
    return {
      error:
        "Google sign-in requires Firebase client configuration. Add the NEXT_PUBLIC_FIREBASE_* values first.",
    };
  }

  try {
    const credential = await signInWithPopup(
      firebaseAuth,
      buildGoogleProvider(),
    );
    const firebaseUser = credential.user;
    await persistFirebaseSession(true);

    const data = await apiClient.post<{ user: User }>(
      API_ENDPOINTS.auth.register,
      {
        name:
          firebaseUser.displayName?.trim() ||
          firebaseUser.email?.trim() ||
          "CocoaGuard user",
        email: firebaseUser.email?.trim() || "",
      },
    );

    return { user: data.user };
  } catch (error) {
    clearAuthToken();

    if (error instanceof ApiError && /email and password/i.test(error.message)) {
      await signOutFirebase(firebaseAuth).catch(() => undefined);
      return {
        error:
          "Google sign-in reached Firebase, but the FastAPI backend is not configured with Firebase Admin credentials.",
      };
    }

    return { error: firebaseErrorMessage(error, "Google sign-in failed.") };
  }
}

export async function registerUser(
  input: SignUpInput,
): Promise<AuthOperationResult> {
  if (firebaseReady && firebaseAuth) {
    try {
      const credential = await createUserWithEmailAndPassword(
        firebaseAuth,
        input.email.trim(),
        input.password,
      );

      if (input.name.trim()) {
        await updateFirebaseProfile(credential.user, {
          displayName: input.name.trim(),
        });
      }

      await persistFirebaseSession(true);
      const data = await apiClient.post<{ user: User }>(
        API_ENDPOINTS.auth.register,
        {
          name: input.name.trim(),
          email: input.email.trim(),
          farmName: input.farmName?.trim(),
          region: input.region?.trim(),
        },
      );
      return { user: data.user };
    } catch (error) {
      return { error: firebaseErrorMessage(error, "Registration failed.") };
    }
  }

  try {
    const data = await apiClient.post<AuthTokenResponse>(
      API_ENDPOINTS.auth.register,
      {
        name: input.name.trim(),
        email: input.email.trim(),
        password: input.password,
        farmName: input.farmName?.trim(),
        region: input.region?.trim(),
      },
      { auth: false },
    );
    return { user: persistLocalSession(data) };
  } catch (error) {
    return {
      error: error instanceof Error ? error.message : "Registration failed.",
    };
  }
}

export async function sendAccountPasswordReset(
  email: string,
): Promise<{ error?: string }> {
  const normalizedEmail = email.trim();
  if (!normalizedEmail) {
    return { error: "Enter the email address for your account." };
  }

  if (!firebaseReady || !firebaseAuth) {
    return {
      error:
        "Password reset emails require Firebase client configuration. Add the NEXT_PUBLIC_FIREBASE_* values first.",
    };
  }

  try {
    await sendPasswordResetEmail(firebaseAuth, normalizedEmail);
    return {};
  } catch (error) {
    if (firebaseErrorCode(error) === "auth/user-not-found") {
      return {};
    }

    return {
      error: firebaseErrorMessage(error, "Password reset email failed."),
    };
  }
}

export async function signOutUser(): Promise<void> {
  try {
    await apiClient.post(API_ENDPOINTS.auth.logout);
  } catch {
    // Clear local state even if the backend logout call cannot complete.
  } finally {
    if (firebaseReady && firebaseAuth) {
      await signOutFirebase(firebaseAuth).catch(() => undefined);
    }
    clearAuthToken();
  }
}

export async function fetchUserActivities(): Promise<ActivityLogEntry[]> {
  return apiClient.get<ActivityLogEntry[]>(API_ENDPOINTS.users.activities);
}

export async function logUserActivity(activity: string): Promise<void> {
  await apiClient.post(API_ENDPOINTS.users.activities, { activity });
}

export async function updateUserProfile(
  input: UpdateProfileInput,
): Promise<AuthOperationResult> {
  try {
    if (firebaseReady && firebaseAuth?.currentUser && input.name.trim()) {
      await updateFirebaseProfile(firebaseAuth.currentUser, {
        displayName: input.name.trim(),
      });
      await persistFirebaseSession(true);
    }

    const user = await apiClient.patch<User>(API_ENDPOINTS.users.profile, {
      name: input.name.trim(),
      email: input.email.trim(),
      phone: input.phone.trim(),
      region: input.region,
      district: input.district.trim(),
    });
    return { user };
  } catch (error) {
    return {
      error: firebaseErrorMessage(error, "Profile update failed."),
    };
  }
}

export async function updateUserFarm(
  farm: UpdateFarmInput,
): Promise<AuthOperationResult> {
  try {
    const user = await apiClient.patch<User>(API_ENDPOINTS.users.farm, farm);
    return { user };
  } catch (error) {
    return {
      error: error instanceof Error ? error.message : "Farm update failed.",
    };
  }
}

export async function updateUserNotifications(
  notifications: NotificationPreferences,
): Promise<AuthOperationResult> {
  try {
    const user = await apiClient.patch<User>(
      API_ENDPOINTS.users.notifications,
      notifications,
    );
    return { user };
  } catch (error) {
    return {
      error:
        error instanceof Error
          ? error.message
          : "Notification update failed.",
    };
  }
}

export async function updateUserAvatar(
  file: File | null,
): Promise<AuthOperationResult> {
  try {
    if (file) {
      const formData = new FormData();
      formData.append("avatar", file);
      const user = await apiClient.upload<User>(
        API_ENDPOINTS.users.avatar,
        formData,
      );
      return { user };
    }

    const user = await apiClient.delete<User>(API_ENDPOINTS.users.avatar);
    return { user };
  } catch (error) {
    return {
      error: error instanceof Error ? error.message : "Avatar update failed.",
    };
  }
}

export async function changeUserPassword(
  input: ChangePasswordInput,
): Promise<AuthOperationResult> {
  try {
    if (firebaseReady && firebaseAuth?.currentUser) {
      const firebaseUser = firebaseAuth.currentUser;
      const email = firebaseUser.email;
      if (!email) {
        return { error: "This Firebase account does not have an email login." };
      }

      const credential = EmailAuthProvider.credential(
        email,
        input.currentPassword,
      );
      await reauthenticateWithCredential(firebaseUser, credential);
      await updateFirebasePassword(firebaseUser, input.newPassword);
      await persistFirebaseSession(true);
    }

    const user = await apiClient.post<User>(
      API_ENDPOINTS.users.changePassword,
      {
        currentPassword: input.currentPassword,
        newPassword: input.newPassword,
      },
    );
    return { user };
  } catch (error) {
    return {
      error: firebaseErrorMessage(error, "Password change failed."),
    };
  }
}

export async function deactivateUserAccount(): Promise<{ error?: string }> {
  try {
    await apiClient.post(API_ENDPOINTS.users.deactivate);
    if (firebaseReady && firebaseAuth) {
      await signOutFirebase(firebaseAuth).catch(() => undefined);
    }
    clearAuthToken();
    return {};
  } catch (error) {
    return {
      error:
        error instanceof Error ? error.message : "Account deactivation failed.",
    };
  }
}

export async function deleteUserAccount(): Promise<{ error?: string }> {
  try {
    await apiClient.delete(API_ENDPOINTS.users.delete);
    if (firebaseReady && firebaseAuth) {
      await signOutFirebase(firebaseAuth).catch(() => undefined);
    }
    clearAuthToken();
    return {};
  } catch (error) {
    return {
      error: error instanceof Error ? error.message : "Account deletion failed.",
    };
  }
}

export { getUserInitials } from "@/lib/user-utils";
