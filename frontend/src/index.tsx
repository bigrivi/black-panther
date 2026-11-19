import { createRoot } from "react-dom/client";

import App from "./App";

import "./i18n";
// Registers per-module page/field/column overrides before the first render.
import "./overrides";

const container = document.getElementById("root") as HTMLElement;
const root = createRoot(container);

root.render(<App />);
