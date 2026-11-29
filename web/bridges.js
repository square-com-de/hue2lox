'use strict';
let bridgeManagementData = [];
const pairingSteps = new Set(),
  bridgeBusy = new Set();
const bridgeMessages = {
  invalid_bridge_ip: t('Bitte eine lokale IPv4-Adresse eingeben, z. B. 192.0.2.136.'),
  invalid_bridge_name: t('Bitte einen Namen für die Bridge eingeben.'),
  bridge_unreachable: t('Bridge nicht erreichbar. IP-Adresse und Netzwerk prüfen.'),
  bridge_certificate_invalid: t(
    'Das Hue-Zertifikat konnte nicht geprüft werden. Es wird keine unsichere Verbindung verwendet.'
  ),
  unsupported_bridge_identity: t('Das Gerät wurde nicht als unterstützte Hue Bridge erkannt.'),
  bridge_identity_mismatch: t('Die Geräteidentität stimmt nicht mit der gespeicherten Bridge überein.'),
  bridge_address_conflict: t('Diese Adresse gehört bereits zu einer anderen eingerichteten Bridge.'),
  press_link_button: t('Die Link-Taste wurde noch nicht erkannt. Bitte an der Bridge drücken und erneut verbinden.'),
  pairing_rejected: t('Die Bridge hat die Kopplung abgelehnt.'),
  pairing_unavailable: t('Kopplung fehlgeschlagen. Verbindung prüfen und erneut versuchen.'),
  pairing_required: t('Diese Bridge muss zuerst gekoppelt werden.'),
  inventory_unavailable: t('Lampen konnten nicht eingelesen werden. Verbindung und Hue-Berechtigung prüfen.'),
  bridge_busy: t('Für diese Bridge läuft bereits ein Vorgang.'),
  bridge_changed_retry: t('Die Bridge wurde zwischenzeitlich geändert. Bitte erneut versuchen.'),
  invalid_inventory: t('Die Bridge hat eine unerwartete Inventur geliefert.'),
  configuration_unavailable: t(
    'Die Bridge-Verwaltung ist noch nicht eingerichtet. Update auf dem LoxBerry vollständig installieren.'
  ),
  bridge_limit: t('Die maximale Anzahl Bridges ist erreicht.'),
  lamp_limit: t('Die maximale Anzahl Lampen ist erreicht.'),
};
function bridgeManagementReset() {
  bridgeManagementData = [];
  pairingSteps.clear();
  bridgeBusy.clear();
  document.querySelector('#bridge-list').replaceChildren();
  document.querySelector('#bridge-message').textContent = '';
}
async function loadBridgeManagement() {
  try {
    const response = await adminRequest('/api/admin/bridges');
    if (!response.ok) throw Error();
    const result = await response.json();
    if (!adminSession) return;
    bridgeManagementData = result.bridges;
    renderBridgeManagement();
  } catch (e) {
    document.querySelector('#bridge-message').textContent = t('Bridge-Liste konnte nicht geladen werden.');
  }
}
function renderBridgeManagement() {
  const list = document.querySelector('#bridge-list');
  list.replaceChildren();
  for (const bridge of bridgeManagementData) {
    const card = node('article', undefined, 'bridge managed-bridge');
    card.append(
      badge(bridge.paired ? t('Gekoppelt') : t('Noch nicht gekoppelt'), bridge.paired ? '' : 'off'),
      node('h3', bridge.name),
      node('div', bridge.host, 'address')
    );
    if (bridge.bridge_id) card.append(node('div', t('Bridge-ID: ') + bridge.bridge_id, 'sub'));
    card.append(
      node(
        'p',
        bridge.light_count +
          t(' erkannte Lampe(n)') +
          (bridge.missing_count ? ' · ' + bridge.missing_count + t(' nicht mehr gefunden') : '')
      )
    );
    if (bridge.last_scan)
      card.append(node('small', t('Zuletzt eingelesen: ') + new Date(bridge.last_scan).toLocaleString(i18n.locale)));
    const actions = node('div', undefined, 'bridge-actions');
    const button = node(
      'button',
      bridgeBusy.has(bridge.id) ? t('Bitte warten …') : bridge.paired ? t('Lampen & Szenen einlesen') : t('Koppeln'),
      'secondary'
    );
    button.disabled = bridgeBusy.has(bridge.id);
    button.addEventListener('click', () => {
      if (bridge.paired) {
        bridgeAction('/api/admin/bridges/scan', { id: bridge.id }, bridge.id);
      } else {
        pairingSteps.has(bridge.id) ? pairingSteps.delete(bridge.id) : pairingSteps.add(bridge.id);
        renderBridgeManagement();
      }
    });
    actions.append(button);
    if (bridge.paired) {
      const again = node('button', t('Neu koppeln'), 'secondary');
      again.disabled = bridgeBusy.has(bridge.id);
      again.addEventListener('click', () => {
        pairingSteps.has(bridge.id) ? pairingSteps.delete(bridge.id) : pairingSteps.add(bridge.id);
        renderBridgeManagement();
      });
      actions.append(again);
    }
    card.append(actions);
    if (pairingSteps.has(bridge.id)) {
      const steps = node('div', undefined, 'pairing-steps');
      steps.append(
        node('strong', t('1. Link-Taste an dieser Hue Bridge drücken.')),
        node(
          'p',
          t(
            '2. Danach innerhalb von 30 Sekunden hier verbinden. Der Hue-Schlüssel wird geschützt auf dem LoxBerry gespeichert.'
          )
        )
      );
      const connect = node(
        'button',
        bridgeBusy.has(bridge.id) ? t('Verbinde …') : t('Link-Taste gedrückt · verbinden'),
        'secondary'
      );
      connect.disabled = bridgeBusy.has(bridge.id);
      connect.addEventListener('click', () =>
        bridgeAction('/api/admin/bridges/pair', { id: bridge.id, replace: bridge.paired }, bridge.id)
      );
      steps.append(connect);
      card.append(steps);
    }
    if (bridge.certificate_sha256) {
      const details = node('details', undefined, 'bridge-certificate');
      details.append(node('summary', t('Zertifikat und Identität')));
      details.append(
        node('p', t('Hue-Zertifikatskette und Bridge-ID geprüft.')),
        node('code', bridge.certificate_sha256)
      );
      card.append(details);
    }
    list.append(card);
  }
}
async function bridgeAction(path, body, id) {
  if (bridgeBusy.has(id)) return;
  bridgeBusy.add(id);
  renderBridgeManagement();
  const message = document.querySelector('#bridge-message');
  message.textContent = path.endsWith('/scan')
    ? t('Lampen und Szenen werden eingelesen …')
    : path.endsWith('/pair')
      ? t('Bridge wird gekoppelt …')
      : t('Bridge wird geprüft …');
  try {
    const response = await adminRequest(path, body);
    const result = await response.json();
    if (!response.ok) {
      message.textContent =
        bridgeMessages[result.error] || t('Vorgang fehlgeschlagen. Anmeldung und Verbindung prüfen.');
      return false;
    }
    pairingSteps.delete(result.bridge.id);
    await Promise.all([loadBridgeManagement(), refresh(), loadLoxone(), loadScenes()]);
    message.textContent =
      result.inventory_ready === false
        ? t('Bridge gekoppelt. Lampen konnten noch nicht eingelesen werden; bitte „Lampen einlesen“ erneut versuchen.')
        : path.endsWith('/add')
          ? result.bridge.paired
            ? t('Vorhandene Bridge aktualisiert.')
            : t('Bridge erkannt. Jetzt „Koppeln“ wählen und die Link-Taste drücken.')
          : result.bridge.light_count +
            t(' Lampe(n) und ') +
            (result.bridge.scene_count || 0) +
            t(' Szene(n) eingelesen. Lampenliste und Loxone-Export sind aktualisiert.');
    return true;
  } catch (e) {
    message.textContent = t('Verbindung unterbrochen. Bitte erneut versuchen.');
    return false;
  } finally {
    bridgeBusy.delete(id);
    renderBridgeManagement();
  }
}
document.querySelector('#bridge-add-form').addEventListener('submit', async event => {
  event.preventDefault();
  const submit = document.querySelector('#bridge-add-submit');
  submit.disabled = true;
  try {
    const success = await bridgeAction(
      '/api/admin/bridges/add',
      {
        name: document.querySelector('#bridge-name').value.trim(),
        host: document.querySelector('#bridge-host').value.trim(),
      },
      'new-bridge'
    );
    if (success) {
      document.querySelector('#bridge-name').value = '';
      document.querySelector('#bridge-host').value = '';
    }
  } finally {
    submit.disabled = false;
  }
});
document.querySelector('#bridge-reload').addEventListener('click', loadBridgeManagement);
