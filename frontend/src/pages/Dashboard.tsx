import { useEffect, useState } from "react";
import {
  Bot,
  FlaskConical,
  Target,
  Activity,
  Database,
  Cpu,
  ArrowUpRight,
  FileBarChart,
} from "lucide-react";
import { getDashboardActivity, getDashboardSummary, getHealth, getOllamaStatus } from "../lib/api";
import type { HealthResponse, OllamaStatusResponse } from "../types";

interface StatCardProps {
  label: string;
  value: number | string;
  icon: React.ElementType;
  hint: string;
}

function StatCard({ label, value, icon: Icon, hint }: StatCardProps) {
  return (
    <div className="rounded-xl border border-line bg-surface p-4 shadow-card">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium text-muted">{label}</p>
          <p className="mt-1.5 text-2xl font-semibold text-ink">{value}</p>
        </div>
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Icon size={18} />
        </div>
      </div>
      <p className="mt-2 text-[11px] text-muted">{hint}</p>
    </div>
  );
}

function Panel({
  title,
  children,
  action,
}: {
  title: string;
  children: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-line bg-surface shadow-card">
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h3 className="text-sm font-semibold text-ink">{title}</h3>
        {action}
      </div>
      <div className="p-4">{children}</div>
    </div>
  );
}

function EmptyState({
  icon: Icon,
  title,
  description,
}: {
  icon: React.ElementType;
  title: string;
  description: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-line bg-bg/50 px-6 py-10 text-center">
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-surface text-muted">
        <Icon size={18} />
      </div>
      <p className="text-sm font-medium text-ink">{title}</p>
      <p className="mt-1 max-w-xs text-xs text-muted">{description}</p>
    </div>
  );
}

export default function Dashboard() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [ollama, setOllama] = useState<OllamaStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<{agents:number;evaluation_runs:number;average_pass_rate:number|null;active_pipelines:number;agent_performance:{agent_id:string;name:string;run_count:number;average_pass_rate:number;last_run_at:string|null}[]}|null>(null);
  const [activity, setActivity] = useState<{type:string;id:string;label:string;created_at:string|null}[]>([]);

  useEffect(() => {
    Promise.all([getHealth(), getOllamaStatus(), getDashboardSummary(), getDashboardActivity()])
      .then(([h, o, s, a]) => {
        setHealth(h);
        setOllama(o);
        setSummary(s);
        setActivity(a);
      })
      .catch(() => setError("Could not reach the ForgeAI backend."));
  }, []);

  const ollamaOk = !!ollama?.available && !!ollama?.model_installed;

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-ink">
          Overview
        </h1>
        <p className="mt-0.5 text-sm text-muted">
          Real-time status of your ForgeAI workspace.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          {error} Make sure the backend server is running on port 8000.
        </div>
      )}

      {/* Stat cards — values reflect real backend state. */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Generated Agents"
          value={summary?.agents ?? "—"}
          icon={Bot}
          hint={summary?.agents ? "Active generated agents." : "No agents created yet."}
        />
        <StatCard
          label="Evaluation Runs"
          value={summary?.evaluation_runs ?? "—"}
          icon={FlaskConical}
          hint={summary?.evaluation_runs ? "Persisted evaluation runs." : "No evaluations run yet."}
        />
        <StatCard
          label="Avg. Evaluation Score"
          value={summary?.average_pass_rate == null ? "—" : `${(summary.average_pass_rate * 100).toFixed(1)}%`}
          icon={Target}
          hint="Available after first evaluation."
        />
        <StatCard
          label="Active Pipelines"
          value={summary?.active_pipelines ?? "—"}
          icon={Activity}
          hint="No pipelines running."
        />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Panel
          title="Agent Performance"
          action={
            <span className="text-[11px] text-muted">last 30 days</span>
          }
        >
          {summary?.agent_performance.length ? <div className="space-y-2">{summary.agent_performance.slice(0,6).map(agent=><div key={agent.agent_id} className="rounded border border-line p-3"><div className="flex items-center justify-between gap-2"><span className="truncate text-sm font-medium">{agent.name}</span><span className="text-sm font-semibold text-primary">{(agent.average_pass_rate*100).toFixed(1)}%</span></div><p className="mt-1 text-xs text-muted">{agent.run_count} completed run{agent.run_count===1?"":"s"}</p></div>)}</div> : <EmptyState
            icon={Activity}
            title="No performance data"
            description="Generate and evaluate an agent to see its score trajectory here."
          />}
        </Panel>

        <Panel title="Ollama Model Status">
          {ollama ? (
            <div className="space-y-3 text-sm">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-muted">
                  <Cpu size={15} /> Connection
                </span>
                <span
                  className={
                    ollama.available
                      ? "font-medium text-primary"
                      : "font-medium text-amber-600"
                  }
                >
                  {ollama.available ? "Connected" : "Unreachable"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted">Configured model</span>
                <span className="font-medium text-ink">
                  {ollama.configured_model}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted">Installed</span>
                <span
                  className={
                    ollama.model_installed
                      ? "font-medium text-primary"
                      : "font-medium text-amber-600"
                  }
                >
                  {ollama.model_installed ? "Yes" : "No"}
                </span>
              </div>
              {!ollama.model_installed && (
                <p className="rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-700">
                  Pull the model with{" "}
                  <code className="font-mono">
                    ollama pull {ollama.configured_model}
                  </code>
                  .
                </p>
              )}
            </div>
          ) : (
            <p className="text-sm text-muted">Checking Ollama…</p>
          )}
        </Panel>

        <Panel title="Database">
          {health ? (
            <div className="space-y-3 text-sm">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 text-muted">
                  <Database size={15} /> Provider
                </span>
                <span className="font-medium text-ink">PostgreSQL</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted">Configured</span>
                <span
                  className={
                    health.database_configured
                      ? "font-medium text-primary"
                      : "font-medium text-amber-600"
                  }
                >
                  {health.database_configured ? "Yes" : "No"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-muted">Environment</span>
                <span className="font-medium text-ink">{health.environment}</span>
              </div>
            </div>
          ) : (
            <p className="text-sm text-muted">Checking database…</p>
          )}
        </Panel>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel
          title="Recent Agent Activity"
          action={
            <span className="inline-flex items-center gap-1 text-xs text-primary">
              Create Agent <ArrowUpRight size={12} />
            </span>
          }
        >
          {activity.filter(x=>x.type==="agent_created").length ? <div className="space-y-2">{activity.filter(x=>x.type==="agent_created").slice(0,5).map(x=><p key={x.id} className="rounded border border-line p-3 text-sm">{x.label}<span className="mt-1 block text-xs text-muted">{x.created_at?new Date(x.created_at).toLocaleString():""}</span></p>)}</div> : <EmptyState
            icon={Bot}
            title="No agents yet"
            description="Start by creating your first agent from the Create Agent workspace."
          />}
        </Panel>

        <Panel
          title="Recent Evaluation Results"
          action={
            <span className="inline-flex items-center gap-1 text-xs text-primary">
              Evaluations <ArrowUpRight size={12} />
            </span>
          }
        >
          {activity.filter(x=>x.type==="evaluation").length ? <div className="space-y-2">{activity.filter(x=>x.type==="evaluation").slice(0,5).map(x=><p key={x.id} className="rounded border border-line p-3 text-sm">{x.label}<span className="mt-1 block text-xs text-muted">{x.created_at?new Date(x.created_at).toLocaleString():""}</span></p>)}</div> : <EmptyState
            icon={FileBarChart}
            title="No evaluations yet"
            description="Evaluation results will appear here after you run an evaluation."
          />}
        </Panel>
      </div>
    </div>
  );
}
