import { api } from "./api";
import { profileMessage } from "./profile";
import "./style.css";

async function showProfile(): Promise<void> {
  const element = document.getElementById("profile") as HTMLElement;
  try {
    const { data, response } = await api.GET("/api/me");
    element.textContent = profileMessage(response.status, data?.user_id);
  } catch {
    element.textContent = "Could not connect to the server.";
  }
}

void showProfile();
