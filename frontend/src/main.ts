import { profileMessage, requestProfile } from "./profile";
import "./style.css";

async function showProfile(): Promise<void> {
  const element = document.querySelector<HTMLParagraphElement>("#profile");
  const panel = element?.closest<HTMLElement>(".profile");
  const details = document.querySelector<HTMLDListElement>("#profile-details");
  const userIdValue = document.querySelector<HTMLElement>("#profile-user-id");
  const signIn = document.querySelector<HTMLAnchorElement>("#sign-in");
  const retry = document.querySelector<HTMLButtonElement>("#retry");
  if (!element || !panel || !details || !userIdValue || !signIn || !retry)
    return;

  let loading = false;
  const loadProfile = async (): Promise<void> => {
    if (loading) return;
    loading = true;
    panel.dataset.state = "loading";
    element.textContent = "Loading profile…";
    retry.setAttribute("aria-disabled", "true");

    let state: "signed-in" | "signed-out" | "error" = "error";
    let message: string;
    let resolvedUserId: string | undefined;
    try {
      const { status, userId } = await requestProfile();
      if (status === 401) state = "signed-out";
      if (status === 200 && userId) {
        state = "signed-in";
        resolvedUserId = userId;
      }
      message = profileMessage(status, userId);
    } catch (error) {
      message =
        error instanceof DOMException && error.name === "TimeoutError"
          ? "The server did not respond."
          : "Could not connect to the server.";
    }

    const restoreFocus = state !== "error" && document.activeElement === retry;
    panel.dataset.state = state;
    element.textContent = message;
    details.hidden = state !== "signed-in";
    userIdValue.textContent = resolvedUserId ?? "";
    signIn.hidden = state !== "signed-out";
    retry.hidden = state !== "error";
    retry.removeAttribute("aria-disabled");
    loading = false;
    if (restoreFocus) {
      if (state === "signed-out") signIn.focus();
      else userIdValue.focus();
    }
  };

  retry.addEventListener("click", () => void loadProfile());
  await loadProfile();
}

void showProfile();
