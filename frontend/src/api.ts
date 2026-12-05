import createClient from "openapi-fetch";
import type { paths } from "./api.generated";

// Same origin only. Auth and routing belong to Bare App Proxy.
export const api = createClient<paths>({
  baseUrl: "",
  credentials: "same-origin",
});
