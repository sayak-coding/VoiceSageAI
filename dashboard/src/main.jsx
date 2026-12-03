import React from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import { ThemeProvider, ToastProvider } from "./state.jsx";
import "./styles.css";

createRoot(document.getElementById("root")).render(
  <ThemeProvider><ToastProvider><App /></ToastProvider></ThemeProvider>,
);
