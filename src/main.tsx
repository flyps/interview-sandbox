import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { HivemindSandboxApp } from "@/components/HivemindSandboxApp";
import "./globals.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <HivemindSandboxApp />
  </StrictMode>,
);
