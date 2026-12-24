import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { configure } from "@testing-library/dom";
import { afterEach } from "vitest";

// Les pages sont chargées à la demande (React.lazy) : le premier affichage d'une page demande plus d'une seconde sur une machine chargée.
configure({ asyncUtilTimeout: 5000 });

afterEach(() => {
  cleanup();
  localStorage.clear();
  document.cookie = "mnemia_csrf=; Max-Age=0; path=/";
});
