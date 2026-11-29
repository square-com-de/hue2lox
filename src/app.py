"""Hue2Lox HTTP(S) server: admin UI and API, health/status and Loxone control commands."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
import os
import socket
import ssl
import threading
import time
from urllib.parse import urlsplit

import admin_auth
import bridge_admin
import config
import dashboard
import discovery
import lamp_types
import loxone_export
import public_address
import request_monitor
import scene_switch
import scenes
import static_assets
from dashboard import overview
from hue_client import BridgeRequestError, decode_json_document, read_status, state_payload, write_state


def parse_request_json(raw):
    """Reject ambiguous/non-standard JSON and fail safely on excessive nesting."""
    try:
        return decode_json_document(raw, strict=True)
    except RecursionError:
        raise ValueError('JSON nesting limit exceeded') from None


class BoundedHTTPSServer(ThreadingHTTPServer):
    """Keep TLS negotiation (when a context is given) out of accept(), with bounded worker resources."""

    handshake_timeout = 5
    request_timeout = 5
    max_connections = 32

    def __init__(self, address, handler, context):
        self.tls_context = context
        self.connection_slots = threading.BoundedSemaphore(self.max_connections)
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        # Never wait for a worker slot in the accept loop.
        if not self.connection_slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.connection_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            if self.tls_context is not None:
                request.settimeout(self.handshake_timeout)
                request = self.tls_context.wrap_socket(request, server_side=True, do_handshake_on_connect=False)
                request.do_handshake()
            request.settimeout(self.request_timeout)
            # The base implementation handles HTTP errors and closes the socket.
            super().process_request_thread(request, client_address)
        except (OSError, ValueError):
            # Incomplete/invalid handshakes contain no useful application data.
            # Do not log their content or credentials.
            self.shutdown_request(request)
        finally:
            self.connection_slots.release()


class Handler(BaseHTTPRequestHandler):
    def handle_one_request(self):
        # A socket timeout is only an inactivity timeout. A client sending one
        # header byte at a time must not keep a worker indefinitely.
        url_token = public_address.request_url.set(None)
        self._header_deadline = time.monotonic() + getattr(self.server, 'request_timeout', 5)
        self._reading_headers = True

        def expire():
            if self._reading_headers:
                try:
                    self.connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        self._header_timer = threading.Timer(max(0, self._header_deadline - time.monotonic()), expire)
        self._header_timer.daemon = True
        self._header_timer.start()
        try:
            super().handle_one_request()
        except OSError:
            # Disconnects and absolute deadline shutdowns are expected.
            self.close_connection = True
        finally:
            self._reading_headers = False
            self._header_timer.cancel()
            public_address.request_url.reset(url_token)

    def parse_request(self):
        try:
            valid = super().parse_request()
            if not valid or time.monotonic() >= self._header_deadline:
                return False
            if 'HUE_PUBLIC_URL' not in os.environ:
                try:
                    if len(self.headers.get_all('Host', [])) != 1:
                        raise ValueError('ambiguous host')
                    url = public_address.direct_url(
                        self.headers.get('Host'), isinstance(self.connection, ssl.SSLSocket)
                    )
                    public_address.request_url.set(url)
                except (ValueError, TypeError):
                    self.send_json(403, {'status': 'error', 'error': 'invalid_origin'})
                    return False
            return True
        finally:
            self._reading_headers = False
            self._header_timer.cancel()

    def read_body_until_deadline(self, length):
        """Read up to length bytes within the request deadline.

        Returns (body, error) where error is None, 'eof', 'timeout' or 'io_error'.
        """
        deadline = time.monotonic() + getattr(self.server, 'request_timeout', 5)
        body = bytearray()
        try:
            while len(body) < length:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return bytes(body), 'timeout'
                self.connection.settimeout(remaining)
                chunk = self.rfile.read1(length - len(body))
                if not chunk:
                    return bytes(body), 'eof'
                body.extend(chunk)
        except TimeoutError:
            return bytes(body), 'timeout'
        except OSError:
            return bytes(body), 'io_error'
        return bytes(body), None

    def read_body(self, length):
        body, error = self.read_body_until_deadline(length)
        if error == 'timeout':
            raise ValueError('body deadline exceeded')
        if error == 'eof':
            raise ValueError('incomplete body')
        if error is not None:
            raise OSError('body read failed')
        return body

    def do_GET(self):
        if self.path in static_assets.REDIRECTS:
            self.send_response(302)
            self.send_header('Location', static_assets.REDIRECTS[self.path])
            self.send_header('Content-Length', '0')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            return
        if request_monitor.control_path(self.path):
            self.wrong_control_method()
            return
        asset = static_assets.load(self.path)
        if asset is not None:
            self.send_asset(*asset)
            return
        route = GET_ROUTES.get(self.path)
        if route is None:
            self.send_error(404)
            return
        route(self)

    def send_asset(self, body, content_type, extra_headers):
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        for name, value in extra_headers.items():
            self.send_header(name, value)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', static_assets.CONTENT_SECURITY_POLICY)
        self.end_headers()
        self.wfile.write(body)

    # GET routes. Admin routes answer 403/401 themselves via require_admin().

    def get_health(self):
        self.send_json(200, {'status': 'ok'})

    def get_legacy_status(self):
        if not config.legacy_enabled():
            self.send_error(404)
            return
        try:
            result = read_status()
        except Exception as error:
            # Never include bridge response bodies, headers, or credentials.
            print('Hue status failed: ' + type(error).__name__, flush=True)
            self.send_json(502, {'status': 'error', 'error': 'bridge_unavailable'})
            return
        self.send_json(200, result)

    def get_session(self):
        entry = self.require_admin()
        if entry:
            self.send_json(200, {'status': 'ok', 'username': entry['username'], 'csrf': entry['csrf']})

    def get_overview(self):
        if not self.require_admin():
            return
        try:
            self.send_json(200, overview())
        except Exception:
            self.send_json(503, {'status': 'error', 'error': 'overview_unavailable'})

    def get_monitor(self):
        if self.require_admin():
            self.send_json(200, {'status': 'ok', **request_monitor.snapshot()})

    def send_admin_config(self, build):
        """Send build() for a signed-in admin; unreadable configuration is a 503."""
        if not self.require_admin():
            return
        try:
            result = build()
        except (ValueError, OSError, KeyError):
            self.send_json(503, {'status': 'error', 'error': 'configuration_unavailable'})
            return
        self.send_json(200, {'status': 'ok', **result})

    def get_bridges(self):
        self.send_admin_config(lambda: {'bridges': bridge_admin.list_bridges()})

    def get_miniserver(self):
        self.send_admin_config(lambda: {'miniserver': discovery.saved_miniserver()})

    def get_lights(self):
        self.send_admin_config(lambda: {'base_url': loxone_export.public_url(), 'lights': loxone_export.lights()})

    def get_scenes(self):
        def build():
            items = scenes.available_scenes()
            for item in items:
                item['writes_enabled'] = config.writes_enabled()
            return {'base_url': loxone_export.public_url(), 'scenes': items}

        self.send_admin_config(build)

    def do_PUT(self):
        self.monitor_reason = None
        self.monitor_handle = request_monitor.begin(self.command, self.client_address[0], self.path)
        try:
            self.control_put()
        finally:
            self.monitor_handle = None
            self.monitor_reason = None

    def wrong_control_method(self):
        self.monitor_reason = None
        self.monitor_handle = (
            request_monitor.begin(self.command, self.client_address[0], self.path)
            if request_monitor.control_path(self.path)
            else None
        )
        try:
            self.close_connection = True
            self.send_response(405)
            self.send_header('Allow', 'PUT')
            self.send_header('Content-Length', '0')
            self.security_headers()
            self.end_headers()
        finally:
            self.monitor_handle = None
            self.monitor_reason = None

    def control_put(self):
        if self.path == '/hue-go/state' and not config.legacy_enabled():
            self.send_json(404, {'status': 'error', 'error': 'not_found'})
            return
        self.close_connection = True
        # Authenticate before resolving the path so unknown and known light/scene
        # paths are indistinguishable to callers without the control token.
        if not config.writes_enabled():
            self.send_json(403, {'status': 'error', 'error': 'writes_disabled'})
            return
        try:
            token = config.control_token_file().read_text().strip()
        except OSError:
            self.send_json(503, {'status': 'error', 'error': 'control_not_configured'})
            return
        authorization = self.headers.get('Authorization', '')
        if len(token) < 32 or not hmac.compare_digest(authorization.encode(), ('Bearer ' + token).encode()):
            self.send_json(401, {'status': 'error', 'error': 'unauthorized'})
            return
        try:
            scene_command = self.path.startswith('/api/scenes/')
            target = (
                scenes.resolve_path(self.path)
                if scene_command
                else (None if self.path == '/hue-go/state' else loxone_export.resolve_path(self.path))
            )
        except (ValueError, OSError, KeyError):
            self.send_json(503, {'status': 'error', 'error': 'configuration_unavailable'})
            return
        if self.path != '/hue-go/state' and target is None:
            self.send_error(404)
            return
        if target is not None:
            request_monitor.update(getattr(self, 'monitor_handle', None), path=self.path)
        if self.headers.get('Transfer-Encoding') is not None or len(self.headers.get_all('Content-Length', [])) != 1:
            self.send_json(400, {'status': 'error', 'error': 'invalid_length'})
            return
        if self.headers.get_content_type() != 'application/json':
            self.send_json(415, {'status': 'error', 'error': 'expected_json'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 1024:
                raise ValueError('invalid length')
            raw, read_error = self.read_body_until_deadline(length)
            handle = getattr(self, 'monitor_handle', None)
            extra = b''
            # Diagnostic only: never use bytes beyond Content-Length for control.
            # The connection is already marked for closure and will never be reused.
            if handle is not None and len(raw) == length:
                try:
                    json.loads(raw)
                except (ValueError, UnicodeError):
                    self.connection.settimeout(0.15)
                    try:
                        extra = self.rfile.read1(64)
                    except OSError:
                        pass
            request_monitor.record_body(handle, raw)
            request_monitor.framing(handle, length, raw, extra, read_error)
            if len(raw) != length:
                raise ValueError('incomplete body')
            state = parse_request_json(raw)
            if scene_command and self.path.endswith('/state'):
                if type(state) is not dict or set(state) != {'on'} or type(state['on']) is not bool:
                    raise ValueError('expected scene switch')
            elif scene_command:
                if type(state) is not dict or set(state) != {'recall'} or state['recall'] is not True:
                    raise ValueError('expected scene recall')
            else:
                state_payload(state)
        except (ValueError, OSError):
            self.send_json(400, {'status': 'error', 'error': 'invalid_state'})
            return
        request_monitor.update(getattr(self, 'monitor_handle', None), values=state)
        if ('kelvin' in state or 'loxone_lumitech' in state) and not config.white_enabled():
            self.send_json(403, {'status': 'error', 'error': 'white_disabled'})
            return
        rgb_command = (
            'rgb' in state
            or 'loxone_rgb' in state
            or ('loxone_lumitech' in state and 0 < state['loxone_lumitech'] < 200000000)
        )
        if rgb_command and not config.color_enabled():
            self.send_json(403, {'status': 'error', 'error': 'color_disabled'})
            return
        try:
            if scene_command:
                result = (
                    scene_switch.control(*target, state['on'])
                    if self.path.endswith('/state')
                    else scenes.recall(*target)
                )
                dashboard.invalidate()
            elif target is None:
                result = write_state(state)
            else:
                result = write_state(state, bridge=target[0], light_id=target[1]['id'])
        except scene_switch.Conflict as error:
            self.send_json(409, {'status': 'error', 'error': str(error)})
            return
        except Exception as error:
            print('Hue command failed: ' + type(error).__name__, flush=True)
            self.send_json(502, {'status': 'error', 'error': 'bridge_command_failed'})
            return
        if result.get('ignored'):
            self.monitor_reason = 'superseded_scene_off'
        self.send_json(200, result)

    def admin_origin(self):
        expected = loxone_export.public_url()
        authority = urlsplit(expected).netloc
        origin = self.headers.get('Origin')
        return (
            self.headers.get('Host') == authority
            and (origin is None or origin == expected)
            and self.headers.get('Sec-Fetch-Site', 'same-origin') in ('same-origin', 'none')
        )

    def require_admin(self, csrf=False):
        try:
            valid_origin = self.admin_origin()
        except ValueError:
            valid_origin = False
        if not valid_origin:
            self.send_json(403, {'status': 'error', 'error': 'invalid_origin'})
            return None
        key, entry = admin_auth.session(self.headers.get('Cookie'))
        if not entry:
            self.send_json(401, {'status': 'error', 'error': 'login_required'})
            return None
        if csrf and not hmac.compare_digest(self.headers.get('X-CSRF-Token', ''), entry['csrf']):
            self.send_json(403, {'status': 'error', 'error': 'invalid_csrf'})
            return None
        self.session_key = key
        return entry

    def read_admin_json(self):
        if self.headers.get('Transfer-Encoding') is not None or len(self.headers.get_all('Content-Length', [])) != 1:
            raise ValueError('invalid length')
        length = int(self.headers.get('Content-Length', '0'))
        if not 0 < length <= 65536 or self.headers.get_content_type() != 'application/json':
            raise ValueError('invalid JSON request')
        raw = self.read_body(length)
        result = parse_request_json(raw)
        if type(result) is not dict:
            raise ValueError('expected object')
        return result

    def do_POST(self):
        if request_monitor.control_path(self.path):
            self.wrong_control_method()
            return
        self.close_connection = True
        if self.path not in POST_ROUTES:
            self.send_error(404)
            return
        try:
            if not self.admin_origin():
                self.send_json(403, {'status': 'error', 'error': 'invalid_origin'})
                return
            if self.path == '/api/admin/login':
                self.post_login()
                return
            entry = self.require_admin(csrf=True)
            if not entry:
                return
            POST_ROUTES[self.path](self, entry, self.read_admin_json())
        except bridge_admin.BridgeError as error:
            self.send_json(error.status, {'status': 'error', 'error': error.code})
        except BridgeRequestError:
            self.send_json(502, {'status': 'error', 'error': 'bridge_unreachable'})
        except (ValueError, TypeError):
            self.send_json(400, {'status': 'error', 'error': 'invalid_request'})
        except (OSError, KeyError):
            self.send_json(503, {'status': 'error', 'error': 'configuration_unavailable'})

    # POST routes. Origin, session and CSRF are checked in do_POST; errors raised
    # here are mapped to JSON responses there.

    def post_login(self):
        body = self.read_admin_json()
        username, password = body.get('username'), body.get('password')
        if (
            type(username) is not str
            or type(password) is not str
            or not 1 <= len(username) <= 64
            or not 1 <= len(password) <= 256
        ):
            raise ValueError('invalid credentials')
        token, entry = admin_auth.login(username, password, self.client_address[0])
        if not entry:
            code = 429 if token == 'limited' else 503 if token == 'unconfigured' else 401
            self.send_json(code, {'status': 'error', 'error': 'login_' + token})
            return
        # Rotate any previous session on successful login.
        old_key, _ = admin_auth.session(self.headers.get('Cookie'), touch=False)
        if old_key:
            admin_auth.logout(old_key)
        self.response_cookie = admin_auth.session_cookie(token, 43200)
        self.send_json(200, {'status': 'ok', 'username': entry['username'], 'csrf': entry['csrf']})

    def post_logout(self, entry, body):
        admin_auth.logout(self.session_key)
        self.response_cookie = admin_auth.session_cookie('', 0)
        self.send_json(200, {'status': 'ok'})

    def post_password(self, entry, body):
        current, new = body.get('current_password'), body.get('new_password')
        if type(current) is not str or type(new) is not str or not 1 <= len(current) <= 256 or not 5 <= len(new) <= 256:
            raise ValueError('invalid password')
        result = admin_auth.change_password(entry['username'], current, new, self.client_address[0])
        if result != 'ok':
            status = 429 if result == 'limited' else 403 if result == 'invalid' else 503
            self.send_json(status, {'status': 'error', 'error': 'password_' + result})
            return
        self.response_cookie = admin_auth.session_cookie('', 0)
        self.send_json(200, {'status': 'ok'})

    def post_token(self, entry, body):
        self.send_json(200, {'status': 'ok', 'token': admin_auth.control_token()})

    def post_monitor(self, entry, body):
        action = {'start': request_monitor.start, 'stop': request_monitor.stop, 'clear': request_monitor.clear}
        self.send_json(200, {'status': 'ok', **action[self.path.rsplit('/', 1)[1]]()})

    def post_discovery(self, entry, body):
        self.send_json(200, {'status': 'ok', **discovery.search(body.get('kind'))})

    def post_miniserver(self, entry, body):
        result = discovery.save_miniserver(body.get('name'), body.get('url'))
        dashboard.invalidate()
        self.send_json(200, {'status': 'ok', 'miniserver': result})

    def post_scene_switch(self, entry, body):
        scene_switch.configure(
            body.get('bridge_id'),
            body.get('scene_id'),
            body.get('group_id'),
            body.get('confirmation'),
            body.get('mode'),
        )
        self.send_json(200, {'status': 'ok'})

    def post_scene_manage(self, entry, body):
        action = self.path.rsplit('/', 1)[1]
        result = bridge_admin.manage_scene(
            body.get('bridge_id'), body.get('scene_id'), action, body.get('ignored', True)
        )
        self.send_json(200, {'status': 'ok', **result})

    def post_light_icon(self, entry, body):
        lamp_types.save_icon(body.get('bridge_id'), body.get('light_id'), body.get('icon'))
        dashboard.invalidate()
        self.send_json(200, {'status': 'ok'})

    def post_light_usage(self, entry, body):
        lamp_types.save_modes(body.get('bridge_id'), body.get('light_id'), body.get('modes'))
        dashboard.invalidate()
        self.send_json(200, {'status': 'ok'})

    def post_light_manage(self, entry, body):
        action = self.path.rsplit('/', 1)[1]
        result = bridge_admin.manage_light(
            body.get('bridge_id'), body.get('light_id'), action, body.get('ignored', True)
        )
        dashboard.invalidate()
        self.send_json(200, {'status': 'ok', **result})

    def post_bridge_add(self, entry, body):
        self.bridge_changed({'bridge': bridge_admin.add_bridge(body.get('name'), body.get('host'))})

    def post_bridge_pair(self, entry, body):
        self.bridge_changed(bridge_admin.pair_bridge(body.get('id'), replace=body.get('replace', False)))

    def post_bridge_scan(self, entry, body):
        self.bridge_changed({'bridge': bridge_admin.scan_bridge(body.get('id'))})

    def bridge_changed(self, result):
        dashboard.invalidate()
        self.send_json(200, {'status': 'ok', **result})

    def post_export(self, entry, body):
        include = body.get('include_token', False)
        if type(include) is not bool:
            raise ValueError('invalid option')
        token = admin_auth.control_token() if include else None
        language = body.get('language', 'de')
        if self.path == '/api/admin/scenes/export':
            xml = loxone_export.export_xml(body.get('scenes'), include, token, kind='scenes', language=language)
        else:
            xml = loxone_export.export_xml(
                body.get('lights'), include, token, variants=body.get('variants'), language=language
            )
        self.send_response(200)
        self.send_header('Content-Type', 'application/xml; charset=utf-8')
        self.send_header('Content-Disposition', 'attachment; filename="Hue2Lox-Loxone.xml"')
        self.send_header('Content-Length', str(len(xml)))
        self.security_headers()
        self.end_headers()
        self.wfile.write(xml)

    def security_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Pragma', 'no-cache')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        if getattr(self, 'response_cookie', None):
            self.send_header('Set-Cookie', self.response_cookie)

    def send_response(self, code, message=None):
        request_monitor.update(
            getattr(self, 'monitor_handle', None), status=code, reason=getattr(self, 'monitor_reason', None)
        )
        super().send_response(code, message)

    def do_PATCH(self):
        self.wrong_control_method()

    def do_DELETE(self):
        self.wrong_control_method()

    def do_HEAD(self):
        self.wrong_control_method()

    def send_json(self, status, result):
        self.monitor_reason = result.get('error') or result.get('reason')
        body = json.dumps(result, separators=(',', ':')).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.security_headers()
        self.end_headers()
        self.wfile.write(body)


GET_ROUTES = {
    '/health': Handler.get_health,
    '/hue-go/status': Handler.get_legacy_status,
    '/api/overview': Handler.get_overview,
    '/api/admin/session': Handler.get_session,
    '/api/admin/bridges': Handler.get_bridges,
    '/api/admin/monitor': Handler.get_monitor,
    '/api/admin/miniserver': Handler.get_miniserver,
    '/api/admin/scenes': Handler.get_scenes,
    '/api/admin/lights': Handler.get_lights,
}

# Login is handled before the session check; the entry only marks the path as known.
POST_ROUTES = {
    '/api/admin/login': None,
    '/api/admin/logout': Handler.post_logout,
    '/api/admin/password': Handler.post_password,
    '/api/admin/token': Handler.post_token,
    '/api/admin/monitor/start': Handler.post_monitor,
    '/api/admin/monitor/stop': Handler.post_monitor,
    '/api/admin/monitor/clear': Handler.post_monitor,
    '/api/admin/discovery': Handler.post_discovery,
    '/api/admin/miniserver': Handler.post_miniserver,
    '/api/admin/scenes/switch': Handler.post_scene_switch,
    '/api/admin/scenes/ignore': Handler.post_scene_manage,
    '/api/admin/scenes/remove': Handler.post_scene_manage,
    '/api/admin/scenes/export': Handler.post_export,
    '/api/admin/lights/icon': Handler.post_light_icon,
    '/api/admin/lights/usage': Handler.post_light_usage,
    '/api/admin/lights/ignore': Handler.post_light_manage,
    '/api/admin/lights/remove': Handler.post_light_manage,
    '/api/admin/export': Handler.post_export,
    '/api/admin/bridges/add': Handler.post_bridge_add,
    '/api/admin/bridges/pair': Handler.post_bridge_pair,
    '/api/admin/bridges/scan': Handler.post_bridge_scan,
}


def tls_context(environ):
    """HTTPS context when TLS_CERT and TLS_KEY are both set, None (plain HTTP) when both are absent."""
    cert, key = environ.get('TLS_CERT'), environ.get('TLS_KEY')
    if cert is None and key is None:
        return None
    if not cert or not key:
        raise ValueError(
            'TLS_CERT and TLS_KEY must both be set and non-empty for HTTPS; '
            'unset both to serve plain HTTP behind a reverse proxy.'
        )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    return context


if __name__ == '__main__':
    try:
        context = tls_context(os.environ)
    except ValueError as error:
        raise SystemExit('Hue2Lox: ' + str(error))
    scene_switch.initialize_defaults()
    server = BoundedHTTPSServer(
        (os.environ.get('BIND_HOST', '0.0.0.0'), int(os.environ.get('PORT', '8443'))), Handler, context
    )
    print('Hue2Lox ' + ('HTTPS' if context else 'HTTP') + ' service ready', flush=True)
    server.serve_forever()
