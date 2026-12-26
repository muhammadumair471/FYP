import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { DemoProvider } from "./context/DemoContext";
import AppRoutes from "./routes/AppRoutes";
import "@fontsource-variable/manrope";
import "./style.css";

createRoot(document.getElementById("root")).render(
  <BrowserRouter>
    <DemoProvider>
      <AppRoutes />
    </DemoProvider>
  </BrowserRouter>,
);
