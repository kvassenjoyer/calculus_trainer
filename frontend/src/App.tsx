import { type ReactNode, useEffect, useState } from "react";
import Layout from "./components/Layout";
import HomePage from "./pages/HomePage";
import TheoryPage from "./pages/TheoryPage";
import TestsPage from "./pages/TestsPage";
import InterviewPage from "./pages/InterviewPage";
import HistoryPage from "./pages/HistoryPage";

const routes: Record<string, ReactNode> = {
  "": <HomePage />,
  theory: <TheoryPage />,
  tests: <TestsPage />,
  interview: <InterviewPage />,
  history: <HistoryPage />
};

export default function App() {
  const [route, setRoute] = useState(window.location.hash.replace("#/", ""));

  useEffect(() => {
    const onHashChange = () => setRoute(window.location.hash.replace("#/", ""));
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  return <Layout>{routes[route] || <HomePage />}</Layout>;
}
