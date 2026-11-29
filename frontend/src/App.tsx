import { Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./pages/Dashboard";
import KnowledgeBase from "./pages/KnowledgeBase";
import CreateAgent from "./pages/CreateAgent";
import AgentLibrary from "./pages/AgentLibrary";
import AgentChat from "./pages/AgentChat";
import Evaluations from "./pages/Evaluations";
import Optimization from "./pages/Optimization";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/create" element={<CreateAgent />} />
        <Route path="/knowledge" element={<KnowledgeBase />} />
        <Route path="/agents" element={<AgentLibrary />} />
        <Route path="/agents/:agentId/chat" element={<AgentChat />} />
        <Route
          path="/evaluations"
          element={<Evaluations />}
        />
        <Route
          path="/optimization"
          element={<Optimization />}
        />
        <Route
          path="/reports"
          element={<Reports />}
        />
        <Route
          path="/settings"
          element={<Settings />}
        />
      </Route>
    </Routes>
  );
}
