import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis, type TooltipProps } from "recharts";
import type { Label } from "@/utils/labels";

export const CHART = {
  teal: "#22c7c9",
  tealDark: "#0f9da2",
  success: "#34d399",
  warning: "#fbbf24",
  danger: "#f87171",
  info: "#60a5fa",
  violet: "#a78bfa",
  neutral: "#64748b",
  grid: "rgba(255,255,255,0.06)",
  axis: "#8b9cb0",
};

const TONE_COLOR: Record<string, string> = {
  teal: CHART.teal, success: CHART.success, warning: CHART.warning, danger: CHART.danger, info: CHART.info,
  violet: CHART.violet, "": CHART.neutral,
};

const axisProps = { stroke: CHART.axis, fontSize: 11, tickLine: false, axisLine: false } as const;

function DarkTooltip({ active, payload, label, unit = "" }: TooltipProps<number, string> & { unit?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="chart-tooltip">
      {label !== undefined && <div className="t">{label}</div>}
      {payload.map((p) => (
        <div key={String(p.dataKey)} style={{ color: p.color }}>
          {p.name} : <b>{typeof p.value === "number" ? p.value.toLocaleString("fr-FR") : p.value}{unit}</b>
        </div>
      ))}
    </div>
  );
}

/** Anneau de répartition à partir d'un dictionnaire {statut: nombre} et de la table de libellés. */
export function StatusDonut({ data, labels, height = 220 }: { data?: Record<string, number>; labels: Record<string, Label>; height?: number }) {
  const rows = Object.entries(data ?? {}).filter(([, v]) => v > 0)
    .map(([k, v]) => ({ key: k, name: labels[k]?.label ?? k, value: v, color: TONE_COLOR[labels[k]?.tone ?? ""] }));
  const total = rows.reduce((s, r) => s + r.value, 0);
  if (!total) return <div className="empty" style={{ padding: 30 }}>Aucune donnée</div>;
  return (
    <div className="row" style={{ gap: 18, alignItems: "center" }}>
      <div style={{ width: height * 0.8, height, position: "relative", flexShrink: 0 }}>
        <ResponsiveContainer>
          <PieChart>
            <Pie data={rows} dataKey="value" nameKey="name" innerRadius="68%" outerRadius="92%" paddingAngle={3}
              stroke="none" cornerRadius={6}>
              {rows.map((r) => <Cell key={r.key} fill={r.color} />)}
            </Pie>
            <Tooltip content={<DarkTooltip />} />
          </PieChart>
        </ResponsiveContainer>
        <div style={{ position: "absolute", inset: 0, display: "grid", placeItems: "center", pointerEvents: "none" }}>
          <div style={{ textAlign: "center" }}>
            <div style={{ fontSize: 26, fontWeight: 800 }}>{total}</div>
            <div className="muted" style={{ fontSize: 11 }}>total</div>
          </div>
        </div>
      </div>
      <div className="stack-sm grow" style={{ maxWidth: 300 }}>
        {rows.map((r) => (
          <div key={r.key} className="row-between" style={{ fontSize: 12.5 }}>
            <span><i style={{ display: "inline-block", width: 10, height: 10, borderRadius: 3, background: r.color, marginRight: 8 }} />{r.name}</span>
            <b>{r.value}</b>
          </div>
        ))}
      </div>
    </div>
  );
}

export function IncidentTrend({ data, height = 240 }: { data: { day: string; created: number; resolved: number }[]; height?: number }) {
  const rows = data.map((d) => ({ ...d, label: new Date(d.day).toLocaleDateString("fr-FR", { day: "2-digit", month: "short" }) }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={rows} margin={{ top: 10, right: 8, left: -18, bottom: 0 }}>
        <defs>
          <linearGradient id="gCreated" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={CHART.danger} stopOpacity={0.35} />
            <stop offset="100%" stopColor={CHART.danger} stopOpacity={0} />
          </linearGradient>
          <linearGradient id="gResolved" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={CHART.teal} stopOpacity={0.4} />
            <stop offset="100%" stopColor={CHART.teal} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke={CHART.grid} vertical={false} />
        <XAxis dataKey="label" {...axisProps} interval="preserveStartEnd" />
        <YAxis {...axisProps} allowDecimals={false} />
        <Tooltip content={<DarkTooltip />} />
        <Area type="monotone" dataKey="created" name="Créés" stroke={CHART.danger} strokeWidth={2} fill="url(#gCreated)" />
        <Area type="monotone" dataKey="resolved" name="Résolus" stroke={CHART.teal} strokeWidth={2} fill="url(#gResolved)" />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function AvailabilityBars({ data, height = 260 }: { data: { name: string; availability: number }[]; height?: number }) {
  const color = (v: number) => (v >= 99.5 ? CHART.success : v >= 97 ? CHART.warning : CHART.danger);
  const min = Math.max(0, Math.floor(Math.min(95, ...data.map((d) => d.availability)) - 1));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ top: 0, right: 16, left: 8, bottom: 0 }}>
        <CartesianGrid stroke={CHART.grid} horizontal={false} />
        <XAxis type="number" domain={[min, 100]} {...axisProps} unit="%" />
        <YAxis type="category" dataKey="name" width={150} {...axisProps} tick={{ fill: "#c3cfdb", fontSize: 11.5 }} />
        <Tooltip content={<DarkTooltip unit=" %" />} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
        <Bar dataKey="availability" name="Disponibilité" radius={[0, 6, 6, 0]} barSize={14}>
          {data.map((d) => <Cell key={d.name} fill={color(d.availability)} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function MetricLine({ data, dataKey, name, color = CHART.teal, unit = "", height = 180, threshold }: {
  data: Record<string, unknown>[]; dataKey: string; name: string; color?: string; unit?: string; height?: number; threshold?: number;
}) {
  const rows = data.map((d) => ({ ...d, label: new Date(String(d.ts)).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }), threshold }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={rows} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
        <CartesianGrid stroke={CHART.grid} vertical={false} />
        <XAxis dataKey="label" {...axisProps} minTickGap={30} />
        <YAxis {...axisProps} />
        <Tooltip content={<DarkTooltip unit={unit} />} />
        {threshold !== undefined && (
          <Line dataKey="threshold" name="Seuil" stroke={CHART.danger} strokeDasharray="5 5" dot={false} strokeWidth={1.2} />
        )}
        <Line type="monotone" dataKey={dataKey} name={name} stroke={color} strokeWidth={2} dot={false} connectNulls={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function KpiHistory({ data, lines, height = 260 }: {
  data: Record<string, unknown>[]; lines: { key: string; name: string; color: string }[]; height?: number;
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 10, right: 8, left: -16, bottom: 0 }}>
        <CartesianGrid stroke={CHART.grid} vertical={false} />
        <XAxis dataKey="day" {...axisProps} tickFormatter={(d: string) => new Date(d).toLocaleDateString("fr-FR", { day: "2-digit", month: "short" })} />
        <YAxis {...axisProps} allowDecimals={false} />
        <Tooltip content={<DarkTooltip />} />
        {lines.map((l) => <Line key={l.key} type="monotone" dataKey={l.key} name={l.name} stroke={l.color} strokeWidth={2} dot={{ r: 3 }} />)}
      </LineChart>
    </ResponsiveContainer>
  );
}
