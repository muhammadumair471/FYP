import { useContext } from "react";
import { DemoContext } from "../context/DemoContext";
export function useDemo() {
  const value = useContext(DemoContext);
  if (!value) throw new Error("useDemo requires DemoProvider");
  return value;
}
