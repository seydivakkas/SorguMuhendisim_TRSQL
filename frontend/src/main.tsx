import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import { StudioShell } from "./shell/StudioShell";

const rootEl = document.getElementById("root");
if (!rootEl) {
  throw new Error("Uygulama kök öğesi (#root) bulunamadı.");
}

createRoot(rootEl).render(
  <StrictMode>
    <StudioShell />
  </StrictMode>,
);
