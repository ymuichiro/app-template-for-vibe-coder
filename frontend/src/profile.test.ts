import { describe, expect, it } from "vitest";
import { profileMessage } from "./profile";

describe("profileMessage", () => {
  it("displays a normalized ID", () => {
    expect(profileMessage(200, "p1_example")).toBe("User ID: p1_example");
  });
  it("prompts for login after a 401 response", () => {
    expect(profileMessage(401)).toBe("Please sign in.");
  });
});
