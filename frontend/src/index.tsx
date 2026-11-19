import { createRoot } from "react-dom/client";

import App from "./App";

import "./i18n";
// Applies each module's translations, field types and page overrides before
// the first render.
import "./modules/register";

const container = document.getElementById("root") as HTMLElement;
const root = createRoot(container);

root.render(<App />);
