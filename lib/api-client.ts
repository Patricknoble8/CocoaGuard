import { ApiError, getErrorMessage } from "@/lib/api-errors";
import { getApiBaseUrl } from "@/lib/api-config";
import { getCurrentFirebaseIdToken } from "@/lib/firebase-client";
import { clearAuthToken, getAuthToken, setAuthToken } from "@/lib/token-storage";

type RequestOptions = Omit<RequestInit, "body"> & {
  body?: BodyInit | Record<string, unknown> | null;
  auth?: boolean;
  json?: boolean;
  timeoutMs?: number;
};

const DEFAULT_REQUEST_TIMEOUT_MS = 15_000;

async function parseResponseBody(response: Response): Promise<unknown> {
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    return response.json().catch(() => null);
  }
  const text = await response.text().catch(() => "");
  return text || null;
}

function buildUrl(path: string): string {
  const base = getApiBaseUrl();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${base}${normalizedPath}`;
}

async function buildHeaders(
  options: RequestOptions,
  hasJsonBody: boolean,
): Promise<Headers> {
  const headers = new Headers(options.headers);

  if (hasJsonBody && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (options.auth !== false) {
    const firebaseToken = await getCurrentFirebaseIdToken();
    if (firebaseToken) {
      setAuthToken(firebaseToken);
    }

    const token = firebaseToken ?? getAuthToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  return headers;
}

function createLocalApiError(
  error: unknown,
  apiBaseUrl: string,
  didTimeout: boolean,
  timeoutMs: number,
): ApiError {
  if (didTimeout) {
    return new ApiError(
      `Local API did not respond within ${Math.round(
        timeoutMs / 1000,
      )} seconds. Start the FastAPI backend at ${apiBaseUrl} and try again.`,
      0,
    );
  }

  if (error instanceof Error && error.name === "AbortError") {
    return new ApiError("Request was cancelled.", 0);
  }

  return new ApiError(
    `Cannot reach the local API at ${apiBaseUrl}. Start the FastAPI backend and try again.`,
    0,
  );
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    body,
    auth,
    json = true,
    timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
    ...init
  } = options;
  const apiBaseUrl = getApiBaseUrl();
  const url = buildUrl(path);

  let requestBody: BodyInit | undefined;
  if (body instanceof FormData || typeof body === "string") {
    requestBody = body;
  } else if (body != null && typeof body === "object" && json) {
    requestBody = JSON.stringify(body);
  }

  const hasJsonBody =
    requestBody != null &&
    !(requestBody instanceof FormData) &&
    typeof requestBody === "string";

  const controller = new AbortController();
  const callerSignal = init.signal;
  let didTimeout = false;
  let timeoutId: ReturnType<typeof setTimeout> | undefined;

  const abortFromCaller = () => controller.abort();

  if (callerSignal?.aborted) {
    controller.abort();
  } else {
    callerSignal?.addEventListener("abort", abortFromCaller, { once: true });
  }

  if (timeoutMs > 0) {
    timeoutId = setTimeout(() => {
      didTimeout = true;
      controller.abort();
    }, timeoutMs);
  }

  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      signal: controller.signal,
      headers: await buildHeaders(options, hasJsonBody),
      body: requestBody,
    });
  } catch (error) {
    throw createLocalApiError(error, apiBaseUrl, didTimeout, timeoutMs);
  } finally {
    if (timeoutId) {
      clearTimeout(timeoutId);
    }
    callerSignal?.removeEventListener("abort", abortFromCaller);
  }

  const payload = await parseResponseBody(response);

  if (response.status === 401 && auth !== false) {
    clearAuthToken();
  }

  if (!response.ok) {
    throw new ApiError(
      getErrorMessage(payload, `Request failed (${response.status}).`),
      response.status,
    );
  }

  if (response.status === 204 || payload == null || payload === "") {
    return undefined as T;
  }

  return payload as T;
}

export const apiClient = {
  get<T>(path: string, options?: Omit<RequestOptions, "method" | "body">) {
    return request<T>(path, { ...options, method: "GET" });
  },

  post<T>(
    path: string,
    body?: RequestOptions["body"],
    options?: Omit<RequestOptions, "method" | "body">,
  ) {
    return request<T>(path, { ...options, method: "POST", body });
  },

  patch<T>(
    path: string,
    body?: RequestOptions["body"],
    options?: Omit<RequestOptions, "method" | "body">,
  ) {
    return request<T>(path, { ...options, method: "PATCH", body });
  },

  put<T>(
    path: string,
    body?: RequestOptions["body"],
    options?: Omit<RequestOptions, "method" | "body">,
  ) {
    return request<T>(path, { ...options, method: "PUT", body });
  },

  delete<T>(path: string, options?: Omit<RequestOptions, "method" | "body">) {
    return request<T>(path, { ...options, method: "DELETE" });
  },

  upload<T>(path: string, formData: FormData, options?: RequestOptions) {
    return request<T>(path, {
      ...options,
      method: "POST",
      body: formData,
      json: false,
    });
  },
};

export { ApiError };
