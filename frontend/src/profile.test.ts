import { describe, expect, it } from "vitest";
import { profileMessage } from "./profile";

describe("profileMessage", () => {
  it("displays a normalized ID", () => {
    expect(profileMessage(200, "p1_example")).toBe("ユーザーID: p1_example");
  });
  it("does not treat unauthorized as logged in", () => {
    expect(profileMessage(401, "forged")).toBe("ログインが必要です。");
  });
});
