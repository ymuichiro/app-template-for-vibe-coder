import { api } from "./api";

const profileTimeoutMs: number = 10_000;

export type ProfilePresentation =
  | { state: "signed-in"; message: string; userId: string }
  | { state: "signed-out" | "error"; message: string };

export function profilePresentation(
  status: number,
  userId: unknown,
): ProfilePresentation {
  if (status === 401)
    return { state: "signed-out", message: "Please sign in." };
  if (status === 200 && typeof userId === "string" && userId) {
    return { state: "signed-in", message: "Signed in.", userId };
  }
  return { state: "error", message: "Could not load your profile." };
}

export async function requestProfile(): Promise<ProfilePresentation> {
  const controller: AbortController = new AbortController();
  const deadline: ReturnType<typeof setTimeout> = setTimeout(
    () =>
      controller.abort(
        new DOMException("Profile request timed out", "TimeoutError"),
      ),
    profileTimeoutMs,
  );
  try {
    const { data, response } = await api.GET("/api/me", {
      signal: controller.signal,
    });
    return profilePresentation(response.status, data?.user_id);
  } finally {
    clearTimeout(deadline);
  }
}
