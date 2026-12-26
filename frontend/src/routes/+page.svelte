<script lang="ts">
  import { onMount } from 'svelte';

  const API_URL = 'http://127.0.0.1:14307';

  interface SafetyOverview {
    metrics: { total_incidents: number; open_hazards: number; ppe_checks: number; ppe_compliance_pct: number };
    incidents: Array<{ id: number; zone: string; incident_type: string; severity: string; description: string; corrective_action: string | null; status: string }>;
    inspections: Array<{ id: number; camera_zone: string; helmet_detected: boolean; vest_detected: boolean; confidence: number; compliant: boolean }>;
  }

  let data: SafetyOverview | null = $state(null);
  let statusMsg = $state('');
  let errorMsg = $state('');
  let zone = $state('Foundry Floor 2');
  let incidentType = $state('RESTRICTED_ZONE');
  let severity = $state('HIGH');
  let description = $state('Forklift entered pedestrian safety lane');
  let cameraZone = $state('Gate-South');
  let actionNotes: Record<number, string> = $state({});

  async function refresh() {
    try {
      const res = await fetch(`${API_URL}/api/safety/overview`);
      if (!res.ok) throw new Error(`Failed to load overview (${res.status})`);
      data = await res.json();
      errorMsg = '';
    } catch (err) {
      errorMsg = err instanceof Error ? err.message : 'Unable to reach WorkSafe API';
    }
  }

  async function reportIncident(e: Event) {
    e.preventDefault();
    errorMsg = '';
    try {
      const res = await fetch(`${API_URL}/api/safety/incidents`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ zone, incident_type: incidentType, severity, description })
      });
      if (!res.ok) throw new Error(`Failed to log incident (${res.status})`);
      statusMsg = `Incident logged for ${zone}.`;
      await refresh();
    } catch (err) {
      errorMsg = err instanceof Error ? err.message : 'Failed to log incident';
    }
  }

  async function verifyAction(id: number) {
    errorMsg = '';
    const corrective_action = (actionNotes[id] || 'Safety barrier verified and operator briefed').trim();
    try {
      const res = await fetch(`${API_URL}/api/safety/incidents/${id}/verify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ corrective_action })
      });
      if (!res.ok) throw new Error(`Verification failed (${res.status})`);
      statusMsg = `Corrective action verified for incident #${id}.`;
      await refresh();
    } catch (err) {
      errorMsg = err instanceof Error ? err.message : 'Verification failed';
    }
  }

  async function runPpeCheck() {
    errorMsg = '';
    try {
      const form = new FormData();
      form.append('camera_zone', cameraZone.trim() || 'Gate-South');
      form.append('compliant_sample', 'true');
      const res = await fetch(`${API_URL}/api/safety/ppe-check`, { method: 'POST', body: form });
      if (!res.ok) throw new Error(`PPE check failed (${res.status})`);
      const body = await res.json();
      statusMsg = `PPE check at ${cameraZone}: ${body.compliant ? 'COMPLIANT' : 'VIOLATION'} (${Math.round(body.confidence * 100)}%)`;
      await refresh();
    } catch (err) {
      errorMsg = err instanceof Error ? err.message : 'PPE check failed';
    }
  }

  onMount(refresh);
</script>

<main style="max-width:1200px;margin:0 auto;padding:16px;box-sizing:border-box;overflow-x:hidden;">
  <header style="display:flex;flex-wrap:wrap;gap:12px;justify-content:space-between;align-items:center;margin-bottom:24px;">
    <div>
      <h1 style="margin:0;color:#fb7185;font-size:28px;">WorkSafe</h1>
      <p style="margin:4px 0 0;color:#94a3b8;">Industrial Safety Intelligence, PPE Vision &amp; Corrective Actions</p>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
      <input aria-label="Camera Zone" bind:value={cameraZone} placeholder="Camera Zone" style="padding:8px;border-radius:6px;background:#1e293b;color:white;border:1px solid #334155;" />
      <button onclick={runPpeCheck} style="padding:8px 14px;border-radius:8px;border:none;background:#e11d48;color:white;font-weight:700;cursor:pointer;">
        Run PPE Camera Check
      </button>
    </div>
  </header>

  {#if statusMsg}
    <div role="status" style="padding:10px 14px;background:#1e293b;border-left:4px solid #34d399;border-radius:6px;margin-bottom:16px;">{statusMsg}</div>
  {/if}
  {#if errorMsg}
    <div role="alert" style="padding:10px 14px;background:#450a0a;border-left:4px solid #f87171;border-radius:6px;margin-bottom:16px;color:#fecaca;">{errorMsg}</div>
  {/if}

  {#if data}
    <section style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:16px;margin-bottom:24px;">
      <div style="background:#111827;padding:16px;border-radius:12px;border:1px solid #1f2937;"><div style="color:#94a3b8;font-size:13px;">Total Incidents</div><div style="font-size:28px;font-weight:700;">{data.metrics.total_incidents}</div></div>
      <div style="background:#111827;padding:16px;border-radius:12px;border:1px solid #1f2937;"><div style="color:#94a3b8;font-size:13px;">Open Hazards</div><div style="font-size:28px;font-weight:700;color:#f87171;">{data.metrics.open_hazards}</div></div>
      <div style="background:#111827;padding:16px;border-radius:12px;border:1px solid #1f2937;"><div style="color:#94a3b8;font-size:13px;">PPE Checks</div><div style="font-size:28px;font-weight:700;">{data.metrics.ppe_checks}</div></div>
      <div style="background:#111827;padding:16px;border-radius:12px;border:1px solid #1f2937;"><div style="color:#94a3b8;font-size:13px;">PPE Compliance</div><div style="font-size:28px;font-weight:700;color:#34d399;">{data.metrics.ppe_compliance_pct}%</div></div>
    </section>

    <section style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:20px;margin-bottom:24px;">
      <div style="background:#111827;padding:16px;border-radius:12px;border:1px solid #1f2937;overflow-x:auto;">
        <h2 style="margin:0 0 12px;font-size:18px;">Risk Register &amp; Corrective Actions</h2>
        <table style="width:100%;border-collapse:collapse;font-size:14px;">
          <thead>
            <tr style="text-align:left;color:#94a3b8;border-bottom:1px solid #1f2937;">
              <th style="padding:8px;">Zone</th><th style="padding:8px;">Type</th><th style="padding:8px;">Severity</th><th style="padding:8px;">Status</th><th style="padding:8px;">Action</th>
            </tr>
          </thead>
          <tbody>
            {#each data.incidents as inc}
              <tr style="border-bottom:1px solid #1e293b;">
                <td style="padding:8px;font-weight:600;">{inc.zone}<div style="font-weight:400;font-size:12px;color:#94a3b8;">{inc.description}</div></td>
                <td style="padding:8px;">{inc.incident_type}</td>
                <td style="padding:8px;">{inc.severity}</td>
                <td style="padding:8px;color:{inc.status === 'VERIFIED' ? '#34d399' : '#fbbf24'};">{inc.status}</td>
                <td style="padding:8px;">
                  {#if inc.status !== 'VERIFIED'}
                    <input aria-label="Corrective action for {inc.id}" bind:value={actionNotes[inc.id]} placeholder="Corrective action..." style="padding:4px 6px;border-radius:4px;background:#1e293b;color:white;border:1px solid #334155;font-size:12px;margin-bottom:4px;width:100%;box-sizing:border-box;" />
                    <button onclick={() => verifyAction(inc.id)} style="padding:4px 10px;border-radius:6px;border:none;background:#10b981;color:#052e16;font-weight:700;cursor:pointer;">Verify Action</button>
                  {:else}
                    <span style="color:#94a3b8;font-size:12px;">{inc.corrective_action || 'Closed'}</span>
                  {/if}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>

      <div style="background:#111827;padding:16px;border-radius:12px;border:1px solid #1f2937;">
        <h2 style="margin:0 0 12px;font-size:18px;">Report Hazard / Incident</h2>
        <form onsubmit={reportIncident} style="display:flex;flex-direction:column;gap:10px;">
          <input aria-label="Hazard Zone" required minlength="2" bind:value={zone} placeholder="Zone" style="padding:8px;border-radius:6px;background:#1e293b;color:white;border:1px solid #334155;" />
          <select aria-label="Incident Type" bind:value={incidentType} style="padding:8px;border-radius:6px;background:#1e293b;color:white;border:1px solid #334155;">
            <option value="RESTRICTED_ZONE">RESTRICTED_ZONE</option>
            <option value="PPE_VIOLATION">PPE_VIOLATION</option>
            <option value="NEAR_MISS">NEAR_MISS</option>
          </select>
          <select aria-label="Severity" bind:value={severity} style="padding:8px;border-radius:6px;background:#1e293b;color:white;border:1px solid #334155;">
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
          </select>
          <input aria-label="Incident Description" required minlength="4" bind:value={description} placeholder="Description" style="padding:8px;border-radius:6px;background:#1e293b;color:white;border:1px solid #334155;" />
          <button type="submit" style="padding:10px;border-radius:8px;border:none;background:#fb7185;color:#0f172a;font-weight:700;cursor:pointer;">Log Incident</button>
        </form>
      </div>
    </section>
  {/if}
</main>
