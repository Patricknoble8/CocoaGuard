export const DEFAULT_LOCAL_API_URL = "http://localhost:8000" as const;

export function getApiBaseUrl(): string {
  const url = process.env.NEXT_PUBLIC_API_URL?.trim() || DEFAULT_LOCAL_API_URL;
  return url.replace(/\/$/, "");
}

export const API_ENDPOINTS = {
  auth: {
    register: "/auth/register",
    login: "/auth/login",
    logout: "/auth/logout",
    me: "/auth/me",
  },
  users: {
    profile: "/users/me/profile",
    farm: "/users/me/farm",
    notifications: "/users/me/notifications",
    avatar: "/users/me/avatar",
    changePassword: "/users/me/change-password",
    deactivate: "/users/me/deactivate",
    delete: "/users/me",
    activities: "/users/me/activities",
  },
  predictions: {
    predict: "/predict",
    list: "/predictions",
    feedbackList: "/predictions/feedback",
    feedback: (predictionId: string) =>
      `/predictions/${encodeURIComponent(predictionId)}/feedback`,
    analytics: {
      dashboard: "/predictions/analytics/dashboard",
      account: "/predictions/analytics/account",
    },
  },
} as const;

export function getPredictionEndpoint(): string {
  return `${getApiBaseUrl()}${API_ENDPOINTS.predictions.predict}`;
}
