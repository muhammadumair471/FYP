import axios from "axios";

// Reserved for the shared FastAPI backend. The local demo makes no API calls.
export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api/v1",
  timeout: 15000,
  headers: { Accept: "application/json" },
});
