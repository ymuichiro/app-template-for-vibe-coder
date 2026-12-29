import { type ProfilePresentation, requestProfile } from "./profile";
import "./vendor/notelligent-ui/notelligent-ui.css";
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
    panel.dataset.state = state;
    element.textContent = message;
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
