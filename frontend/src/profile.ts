import { api } from "./api";

const profileTimeoutMs: number = 10_000;

export async function requestProfile(): Promise<{
  status: number;
  userId: string | undefined;
}> {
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
    return { status: response.status, userId: data?.user_id };
  } finally {
    clearTimeout(deadline);
  }
}

export function profileMessage(status: number, userId?: string): string {
  if (status === 401) return "Please sign in.";
  if (status === 200 && userId) return `User ID: ${userId}`;
  return "Could not load your profile.";
}
