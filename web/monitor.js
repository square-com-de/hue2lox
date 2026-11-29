'use strict';
let monitorData = null,
  monitorBusy = false,
  monitorActionBusy = false,
  monitorRevision = 0;
const monitorResults = {
  superseded_scene_off: t('Überholtes AUS ignoriert – kein Hue-Befehl'),
  scene_switch_configuration_changed: t('Szenenzuordnung geändert – erneut bestätigen'),
  scene_switch_ownership_unknown: t('Szenenzustand unbekannt – zuerst EIN senden'),
  scene_switch_overlapping_group_active: t('Überlappende Gruppe aktiv – zuerst ausschalten'),
  pending: t('Wird verarbeitet'),
  accepted: t('Von Hue bestätigt'),
  unauthorized: t('Token fehlt oder ungültig'),
  writes_disabled: t('Steuerung gesperrt'),
  control_not_configured: t('Steuerungs-Token nicht eingerichtet'),
  invalid_length: t('Ungültige Länge'),
  expected_json: t('Content-Type muss application/json sein'),
  invalid_state: t('Ungültiger Body / Steuerungswert'),
  white_disabled: t('Weißsteuerung gesperrt'),
  color_disabled: t('Farbsteuerung gesperrt'),
  bridge_command_failed: t('Hue-Aufruf fehlgeschlagen'),
  configuration_unavailable: t('Konfiguration nicht verfügbar'),
  not_found: t('Pfad unbekannt oder Ziel nicht verfügbar'),
  method_not_allowed: t('Falsche HTTP-Methode – PUT verwenden'),
  request_rejected: t('Anfrage abgelehnt'),
  recording_stopped: t('Aufzeichnung endete vor der Antwort'),
};
function framingText(f) {
  if (!f) return '';
  return (
    t('Bytes: angekündigt ') +
    f.declared_bytes +
    t(', gelesen ') +
    f.read_bytes +
    t('; Anfang: ') +
    f.leading_whitespace_bytes +
    t(' Leerzeichen/Whitespace (CR ') +
    f.leading_cr +
    ', LF ' +
    f.leading_lf +
    t('); Ende: ') +
    f.trailing_whitespace_bytes +
    ' Whitespace (CR ' +
    f.trailing_cr +
    ', LF ' +
    f.trailing_lf +
    t('); schließende Klammer: ') +
    (f.ends_with_object_close ? t('ja') : t('nein')) +
    t('; zusätzliche Bytes: ') +
    f.extra_bytes +
    t('; JSON mit Zusatzbytes vollständig: ') +
    (f.json_complete_with_extra ? t('ja') : t('nein')) +
    (f.read_error ? t('; Lesefehler: ') + f.read_error : '')
  );
}
function resetMonitor() {
  monitorRevision++;
  monitorData = null;
  document.querySelector('#monitor-events').replaceChildren();
  document.querySelector('#monitor-state').textContent = t('Ausgeschaltet');
  document.querySelector('#monitor-message').textContent = '';
  document.querySelector('#monitor-stop').disabled = true;
}
function renderMonitor() {
  if (!monitorData) return;
  const data = monitorData;
  document.querySelector('#monitor-state').textContent = data.active
    ? t('Aufzeichnung läuft · noch ') +
      Math.floor(data.remaining_seconds / 60) +
      ':' +
      String(data.remaining_seconds % 60).padStart(2, '0') +
      ' · ' +
      data.events.length +
      '/' +
      data.limit +
      t(' Einträge')
    : t('Aufzeichnung gestoppt · ') + data.events.length + t(' gespeicherte Einträge');
  document.querySelector('#monitor-stop').disabled = !data.active || monitorActionBusy;
  document.querySelector('#monitor-start').disabled = data.active || monitorActionBusy;
  document.querySelector('#monitor-clear').disabled = monitorActionBusy;
  const list = document.querySelector('#monitor-events');
  list.replaceChildren();
  if (!data.events.length)
    list.append(
      node(
        'p',
        data.active
          ? t('Warte auf Steuerungsanfragen. Jetzt einen Loxone-Ausgang testen.')
          : t('Starte das Testprotokoll und löse danach einen Loxone-Befehl aus.'),
        'info'
      )
    );
  for (const event of [...data.events].reverse()) {
    const card = node('article', undefined, 'monitor-entry');
    card.append(
      node(
        'strong',
        new Date(event.time).toLocaleTimeString(i18n.locale) + ' · ' + event.source + ' · ' + event.method
      ),
      node('code', event.path)
    );
    if (event.framing) card.append(node('p', framingText(event.framing), 'sub'));
    if (event.body !== undefined)
      card.append(
        node('p', t('Body (bereinigt)'), 'sub'),
        node('code', monitorBody(event.body)),
        node(
          'p',
          event.body_detail === 'parsed'
            ? t('JSON lesbar; Feldtypen und Werte werden separat geprüft.')
            : monitorDetail(event.body_detail),
          'sub'
        )
      );
    if (Object.keys(event.values).length) card.append(node('code', JSON.stringify(event.values)));
    card.append(
      node(
        'p',
        (event.http_status ? 'HTTP ' + event.http_status + ' · ' : '') +
          (monitorResults[event.result] || t('Ergebnis nicht verfügbar')) +
          (event.duration_ms !== undefined ? ' · ' + event.duration_ms + ' ms' : ''),
        event.http_status >= 400 ? 'error' : 'sub'
      )
    );
    list.append(card);
  }
}
async function loadMonitor() {
  if (monitorBusy || monitorActionBusy || !adminSession) return;
  monitorBusy = true;
  const session = adminSession,
    revision = monitorRevision;
  try {
    const response = await adminRequest('/api/admin/monitor');
    if (!response.ok) throw Error();
    const result = await response.json();
    if (session !== adminSession || revision !== monitorRevision) return;
    monitorData = result;
    renderMonitor();
  } catch (error) {
    if (session === adminSession)
      document.querySelector('#monitor-message').textContent = t(
        'Monitor konnte nicht geladen werden. Verbindung prüfen.'
      );
  } finally {
    monitorBusy = false;
  }
}
async function monitorAction(action) {
  if (monitorActionBusy || !adminSession) return;
  monitorActionBusy = true;
  monitorRevision++;
  renderMonitor();
  const session = adminSession;
  try {
    const response = await adminRequest('/api/admin/monitor/' + action, {});
    if (!response.ok) throw Error();
    const result = await response.json();
    if (session !== adminSession) return;
    monitorData = result;
    document.querySelector('#monitor-message').textContent =
      action === 'start'
        ? t('Aufzeichnung gestartet. Vorherige Einträge wurden geleert.')
        : action === 'stop'
          ? t('Aufzeichnung beendet.')
          : t('Einträge geleert.');
  } catch (error) {
    if (session === adminSession)
      document.querySelector('#monitor-message').textContent = t('Vorgang fehlgeschlagen. Bitte erneut versuchen.');
  } finally {
    monitorActionBusy = false;
    if (session === adminSession) renderMonitor();
  }
}
for (const action of ['start', 'stop', 'clear'])
  document.querySelector('#monitor-' + action).addEventListener('click', () => monitorAction(action));
document.querySelector('#monitor-copy').addEventListener('click', async () => {
  try {
    if (!monitorData) return;
    const text = monitorData.events
      .map(e =>
        [
          e.time,
          e.source,
          e.method,
          e.path,
          e.body === undefined ? JSON.stringify(e.values) : 'Body: ' + monitorBody(e.body),
          e.body_detail === 'parsed' ? t('JSON lesbar') : monitorDetail(e.body_detail) || '',
          framingText(e.framing),
          e.http_status || '—',
          monitorResults[e.result] || e.result,
        ].join(' | ')
      )
      .join('\n');
    await navigator.clipboard.writeText(text);
    document.querySelector('#monitor-message').textContent = t('Bereinigtes Protokoll kopiert.');
  } catch (error) {
    document.querySelector('#monitor-message').textContent = t(
      'Kopieren nicht möglich. Einträge im Browser markieren und kopieren.'
    );
  }
});
setInterval(() => {
  if (adminSession && !document.hidden && !document.querySelector('#page-monitor').hidden) loadMonitor();
}, 2000);

function monitorDetail(detail) {
  const match = /^invalid_json:(\d+):(\d+)$/.exec(detail || '');
  return match ? t('JSON ungültig: Zeile ') + match[1] + t(', Spalte ') + match[2] : detail;
}

function monitorBody(body) {
  const labels = {
    '[number_out_of_range]': '[Zahl außerhalb Diagnosebereich]',
    '[redacted_text]': '[Text ausgeblendet]',
    '[invalid_type]': '[Falscher Datentyp]',
    '[redacted_nesting]': '[Verschachtelung ausgeblendet]',
    '[other_fields]': '[weitere Felder]',
    '[redacted_field]': '[Feld ausgeblendet]',
    '[redacted]': '[ausgeblendet]',
  };
  return String(body).replace(
    /\[(?:number_out_of_range|redacted_text|invalid_type|redacted_nesting|other_fields|redacted_field|redacted)\]/g,
    value => t(labels[value])
  );
}
