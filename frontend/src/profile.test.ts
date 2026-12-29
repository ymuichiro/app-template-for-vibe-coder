import { describe, expect, it, vi } from "vitest";
import { api } from "./api";
import { profilePresentation, requestProfile } from "./profile";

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
        state: "signed-in",
        message: "Signed in.",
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

describe("profilePresentation", () => {
  it("announces sign-in without repeating the visible ID", () => {
    expect(profilePresentation(200, "p1_example")).toEqual({
      state: "signed-in",
      message: "Signed in.",
      userId: "p1_example",
    });
  });

  it("prompts for login after a 401 response without using any ID", () => {
    expect(profilePresentation(401, "p1_example")).toEqual({
      state: "signed-out",
      message: "Please sign in.",
    });
  });

  it.each([undefined, "", 42, {}, null])(
    "does not announce sign-in for an incomplete or malformed ID (%s)",
    (userId: unknown) => {
      expect(profilePresentation(200, userId)).toEqual({
        state: "error",
        message: "Could not load your profile.",
      });
    },
  );

  it("does not display a user ID from a failed response", () => {
    expect(profilePresentation(503, "p1_example")).toEqual({
      state: "error",
      message: "Could not load your profile.",
    });
  });
});
