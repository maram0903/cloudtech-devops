import { useState } from "react";
import { Check, Megaphone, SlidersHorizontal, Timer } from "lucide-react";
import { adminApi, incidentApi, notificationApi } from "@/api";
import { useAuth } from "@/auth/AuthContext";
import { useAsync } from "@/hooks/useAsync";
import { Button, Card, ErrorBox, Field, Input, LabelBadge, Loading, Select, Switch, Textarea, useToast } from "@/components/ui";
import type { Setting, SlaRule } from "@/types";
import { PRIORITY, ROLE, options } from "@/utils/labels";
import { fmtDateTime, fmtMinutes } from "@/utils/format";

const CATEGORY: Record<string, string> = {
  general: "Général", security: "Sécurité", monitoring: "Supervision", notifications: "Notifications",
};

function SettingRow({ s, editable, onSaved }: { s: Setting; editable: boolean; onSaved: () => void }) {
  const toast = useToast();
  const [value, setValue] = useState<unknown>(s.value);
  const [saving, setSaving] = useState(false);
  const changed = JSON.stringify(value) !== JSON.stringify(s.value);
  const save = async (v = value) => {
    setSaving(true);
    try { await adminApi.updateSetting(s.key, v); toast.success("Paramètre enregistré"); onSaved(); }
    catch (e) { toast.error(e); setValue(s.value); }
    setSaving(false);
  };
  return (
    <div className="list-item">
      <div className="grow">
        <div style={{ fontWeight: 600, fontSize: 13 }}>{s.label}</div>
        <div className="cell-sub mono">{s.key}{s.updated_by && <span className="faint"> · modifié par {s.updated_by} {fmtDateTime(s.updated_at)}</span>}</div>
      </div>
      {typeof s.value === "boolean" ? (
        <Switch checked={Boolean(value)} disabled={!editable || saving} onChange={(v) => { setValue(v); save(v); }} />
      ) : (
        <div className="row" style={{ gap: 8 }}>
          <Input style={{ width: 200 }} disabled={!editable} type={typeof s.value === "number" ? "number" : "text"}
            value={String(value ?? "")} onChange={(e) => setValue(typeof s.value === "number" ? Number(e.target.value) : e.target.value)} />
          {changed && <Button size="sm" variant="primary" iconOnly loading={saving} icon={<Check size={15} />} onClick={() => save()} aria-label="Enregistrer" />}
        </div>
      )}
    </div>
  );
}

function SlaRow({ rule, editable, onSaved }: { rule: SlaRule; editable: boolean; onSaved: () => void }) {
  const toast = useToast();
  const [resp, setResp] = useState(rule.response_minutes);
  const [res, setRes] = useState(rule.resolution_minutes);
  const changed = resp !== rule.response_minutes || res !== rule.resolution_minutes;
  return (
    <tr>
      <td><LabelBadge map={PRIORITY} value={rule.severity} /></td>
      <td><Input type="number" min={1} style={{ width: 110 }} disabled={!editable} value={resp} onChange={(e) => setResp(Number(e.target.value))} />
        <span className="cell-sub"> {fmtMinutes(resp)}</span></td>
      <td><Input type="number" min={1} style={{ width: 110 }} disabled={!editable} value={res} onChange={(e) => setRes(Number(e.target.value))} />
        <span className="cell-sub"> {fmtMinutes(res)}</span></td>
      <td style={{ textAlign: "right" }}>{changed && <Button size="sm" variant="primary" onClick={async () => {
        try { await incidentApi.updateSla(rule.severity, { response_minutes: resp, resolution_minutes: res }); toast.success("Règle SLA mise à jour"); onSaved(); }
        catch (e) { toast.error(e); }
      }}>Enregistrer</Button>}</td>
    </tr>
  );
}

function Broadcast() {
  const toast = useToast();
  const [roles, setRoles] = useState("employee");
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  return (
    <Card title="Diffuser une annonce" icon={<Megaphone size={18} />} subtitle="Notification envoyée à tous les comptes d'un rôle.">
      <div className="stack">
        <div className="form-grid">
          <Field label="Destinataires"><Select value={roles} onChange={(e) => setRoles(e.target.value)} options={options(ROLE)} /></Field>
          <Field label="Titre" required><Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Maintenance planifiée…" /></Field>
          <Field label="Message" className="full"><Textarea rows={2} value={message} onChange={(e) => setMessage(e.target.value)} /></Field>
        </div>
        <div className="row" style={{ justifyContent: "flex-end" }}>
          <Button variant="primary" loading={sending} disabled={title.trim().length < 3} onClick={async () => {
            setSending(true);
            try {
              const r = await notificationApi.broadcast({ roles: [roles], title, message });
              toast.success(`Annonce envoyée à ${r.recipients} destinataire(s)`); setTitle(""); setMessage("");
            } catch (e) { toast.error(e); }
            setSending(false);
          }}>Envoyer</Button>
        </div>
      </div>
    </Card>
  );
}

export default function SettingsTab() {
  const { can } = useAuth();
  const settings = useAsync(() => adminApi.settings(), []);
  const sla = useAsync(() => incidentApi.slaRules(), []);
  const editable = can("settings:manage");

  if (settings.loading && !settings.data) return <Loading />;
  const groups = (settings.data ?? []).reduce<Record<string, Setting[]>>((acc, s) => {
    (acc[s.category] ??= []).push(s);
    return acc;
  }, {});

  return (
    <div className="grid grid-2">
      <div className="stack">
        <ErrorBox error={settings.error} onRetry={settings.reload} />
        {Object.entries(groups).map(([cat, items]) => (
          <Card key={cat} title={CATEGORY[cat] ?? cat} icon={<SlidersHorizontal size={18} />}>
            {items.map((s) => <SettingRow key={s.key} s={s} editable={editable} onSaved={settings.reload} />)}
          </Card>
        ))}
      </div>
      <div className="stack">
        <Card title="Règles SLA des incidents" icon={<Timer size={18} />} flush
          subtitle="Délais de prise en charge et de résolution par sévérité (minutes).">
          {sla.loading ? <Loading rows={4} /> : (
            <div className="table-wrap" style={{ marginTop: 12 }}><table className="table">
              <thead><tr><th>Sévérité</th><th>Prise en charge</th><th>Résolution</th><th /></tr></thead>
              <tbody>{sla.data?.map((r) => <SlaRow key={r.severity} rule={r} editable={editable} onSaved={sla.reload} />)}</tbody>
            </table></div>
          )}
        </Card>
        {can("notifications:broadcast") && <Broadcast />}
      </div>
    </div>
  );
}
