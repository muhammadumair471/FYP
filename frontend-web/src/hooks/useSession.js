import { useSyncExternalStore } from "react";
import { session } from "../services/api";
export function useSession() {
  return useSyncExternalStore(session.subscribe, session.read);
}
