import { describe, expect, it, vi } from "vitest";
import { api } from "./api";
import { profileMessage, requestProfile } from "./profile";

describe("requestProfile", () => {
  it("aborts a stalled request and allows a fresh request to succeed", async () => {
    vi.useFakeTimers();
    const request = vi
      .spyOn(api, "GET")
      .mockImplementationOnce(async (_path, options) => {
        const signal = options?.signal;
        if (!signal) throw new Error("Expected a request deadline");
        return new Promise((_resolve, reject) => {
          signal.addEventListener("abort", () => reject(signal.reason), {
            once: true,
          });
        });
      })
      .mockResolvedValueOnce({
        data: { user_id: "p1_example" },
        response: new Response(null, { status: 200 }),
      });

    try {
      const timeout = expect(requestProfile()).rejects.toMatchObject({
        name: "TimeoutError",
      });
      await vi.advanceTimersByTimeAsync(10_000);
      await timeout;
      await expect(requestProfile()).resolves.toEqual({
        status: 200,
        userId: "p1_example",
      });
      expect(request).toHaveBeenCalledTimes(2);
      expect(vi.getTimerCount()).toBe(0);
    } finally {
      request.mockRestore();
      vi.useRealTimers();
    }
  });
});

describe("profileMessage", () => {
  it("announces sign-in without repeating the visible ID", () => {
    expect(profileMessage(200, "p1_example")).toBe("Signed in.");
  });
  it("prompts for login after a 401 response", () => {
    expect(profileMessage(401)).toBe("Please sign in.");
  });
  it("reports unavailable information for a failed or incomplete response", () => {
    expect(profileMessage(503, "p1_example")).toBe(
      "Could not load your profile.",
    );
    expect(profileMessage(200)).toBe("Could not load your profile.");
  });
});
