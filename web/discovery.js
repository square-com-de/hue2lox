'use strict';
let discoveryBusy = false;
function renderMiniserverLink(server) {
  const link = document.querySelector('#miniserver-open');
  link.hidden = !server;
  if (server) {
    link.href = server.url;
    document.querySelector('#miniserver-summary').textContent = server.name + ' · ' + server.url;
  } else {
    link.removeAttribute('href');
    document.querySelector('#miniserver-summary').textContent = t('Unter Loxone-Einstellungen einrichten');
  }
}
function resetDiscovery() {
  for (const kind of ['hue', 'miniserver']) {
    document.querySelector('#discover-' + kind + '-results').replaceChildren();
    document.querySelector('#discover-' + kind + '-message').textContent = '';
  }
  document.querySelector('#miniserver-url').value = '';
  document.querySelector('#miniserver-name').value = 'Loxone Miniserver';
  document.querySelector('#miniserver-message').textContent = '';
  renderMiniserverLink(null);
}
async function loadMiniserver() {
  const session = adminSession;
  if (!session) return;
  try {
    const response = await adminRequest('/api/admin/miniserver');
    if (!response.ok) throw Error();
    const result = await response.json();
    if (session !== adminSession) return;
    document.querySelector('#miniserver-name').value = result.miniserver?.name || 'Loxone Miniserver';
    document.querySelector('#miniserver-url').value = result.miniserver?.url || '';
    renderMiniserverLink(result.miniserver);
  } catch (error) {
    if (session === adminSession)
      document.querySelector('#miniserver-message').textContent = t('Gespeicherter Link konnte nicht geladen werden.');
  }
}
async function findDevices(kind) {
  if (discoveryBusy) return;
  discoveryBusy = true;
  const session = adminSession;
  const button = document.querySelector('#discover-' + kind),
    message = document.querySelector('#discover-' + kind + '-message'),
    list = document.querySelector('#discover-' + kind + '-results');
  button.disabled = true;
  message.textContent = t('Suche im lokalen Netzwerk …');
  list.replaceChildren();
  try {
    const response = await adminRequest('/api/admin/discovery', { kind });
    if (!response.ok) throw Error();
    const result = await response.json();
    if (session !== adminSession) return;
    for (const device of result.devices) {
      const row = node('div', undefined, 'discovery-result');
      row.append(node('span', device.name + ' · ' + (device.url || device.host)));
      const use = node(
        'button',
        kind === 'hue' ? t('Zum Hinzufügen übernehmen') : t('Adresse übernehmen'),
        'secondary'
      );
      use.onclick = () => {
        if (kind === 'hue') {
          document.querySelector('#bridge-name').value = device.name;
          document.querySelector('#bridge-host').value = device.host;
          message.textContent = t('Adresse übernommen. Unten Name anpassen und „Bridge prüfen und hinzufügen“ wählen.');
          document.querySelector('#bridge-name').focus();
        } else {
          document.querySelector('#miniserver-name').value = device.name;
          document.querySelector('#miniserver-url').value = device.url;
          message.textContent = t('Adresse übernommen. Webadresse prüfen und „Link speichern“ wählen.');
          document.querySelector('#miniserver-url').focus();
        }
      };
      row.append(use);
      list.append(row);
    }
    message.textContent =
      result.warning === 'search_busy'
        ? t('Es läuft bereits eine Suche. Bitte gleich erneut versuchen.')
        : result.devices.length
          ? result.devices.length + t(' Gerät(e) im Netzwerk gemeldet. Bitte das passende auswählen.')
          : t(
              'Keine Geräte gefunden. Docker, Firewall oder getrennte Netzwerke können die Suche begrenzen. Adresse unten manuell eingeben.'
            );
  } catch (error) {
    if (session === adminSession)
      message.textContent = t('Netzwerksuche derzeit nicht möglich. Bitte Adresse manuell eingeben.');
  } finally {
    discoveryBusy = false;
    button.disabled = false;
  }
}
document.querySelector('#discover-hue').addEventListener('click', () => findDevices('hue'));
document.querySelector('#discover-miniserver').addEventListener('click', () => findDevices('miniserver'));
document.querySelector('#miniserver-form').addEventListener('submit', async event => {
  event.preventDefault();
  const button = document.querySelector('#miniserver-save'),
    message = document.querySelector('#miniserver-message'),
    session = adminSession;
  button.disabled = true;
  try {
    const response = await adminRequest('/api/admin/miniserver', {
      name: document.querySelector('#miniserver-name').value.trim(),
      url: document.querySelector('#miniserver-url').value.trim(),
    });
    if (session !== adminSession) return;
    if (!response.ok) {
      message.textContent = t(
        'Bitte HTTP-/HTTPS-Adresse mit lokaler IPv4 oder .local-Hostname eingeben, ohne Zugangsdaten oder zusätzlichen Pfad.'
      );
      return;
    }
    const result = await response.json();
    renderMiniserverLink(result.miniserver);
    await refresh();
    message.textContent = result.miniserver
      ? t('Link gespeichert. Auf der Übersicht kannst du Loxone öffnen.')
      : t('Link entfernt.');
  } catch (error) {
    if (session === adminSession) message.textContent = t('Link konnte nicht gespeichert werden.');
  } finally {
    button.disabled = false;
  }
});
