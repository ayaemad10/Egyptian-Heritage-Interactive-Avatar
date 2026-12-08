import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "../../frontend/src/App";
import "../../frontend/src/styles.css";

const root = createRoot(document.getElementById("root")!);
root.render(<StrictMode><App /></StrictMode>);
(window as unknown as { __unmount: () => void }).__unmount = () => root.unmount();
