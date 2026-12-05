import React from "react";
import ReactDOM from "react-dom/client";
import { App } from "./App";
import "./styles/workstation.css";

const rootEl = document.getElementById("root");
if (!rootEl) {
  throw new Error("Root DOM element #root not found.");
}

ReactDOM.createRoot(rootEl).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
