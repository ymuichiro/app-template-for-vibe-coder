import "./vendor/notelligent-ui/notelligent-ui.css";
import "./style.css";
import { type ProfilePresentation, requestProfile } from "./profile";
import {
  applyButton,
  applyStatus,
} from "./vendor/notelligent-ui/notelligent-ui.mjs";

async function showProfile(): Promise<void> {
  const element = document.querySelector<HTMLParagraphElement>("#profile");
  const panel = element?.closest<HTMLElement>(".profile");
  const details = document.querySelector<HTMLDListElement>("#profile-details");
  const userIdValue = document.querySelector<HTMLElement>("#profile-user-id");
  const signIn = document.querySelector<HTMLAnchorElement>("#sign-in");
  const retry = document.querySelector<HTMLButtonElement>("#retry");
  if (!element || !panel || !details || !userIdValue || !signIn || !retry)
    return;

  applyButton(retry);
  const showStatus = (
    state: ProfilePresentation["state"] | "loading",
    message: string,
  ): void => {
    panel.dataset.state = state;
    applyStatus(element, { tone: state === "error" ? "error" : "neutral" });
    element.textContent = message;
  };

  let loading = false;
  const loadProfile = async (): Promise<void> => {
    if (loading) return;
    loading = true;
    showStatus("loading", "Loading profile…");
    retry.setAttribute("aria-disabled", "true");

    let presentation: ProfilePresentation;
    try {
      presentation = await requestProfile();
    } catch (error) {
      presentation = {
        state: "error",
        message:
          error instanceof DOMException && error.name === "TimeoutError"
            ? "The server did not respond."
            : "Could not connect to the server.",
      };
    }

    const { state, message } = presentation;
    const restoreFocus = state !== "error" && document.activeElement === retry;
    showStatus(state, message);
    details.hidden = state !== "signed-in";
    userIdValue.textContent = state === "signed-in" ? presentation.userId : "";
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
