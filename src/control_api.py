"""Loxone control commands: PUT /api/lights/..., /api/scenes/... and /hue-go/state.

Mixed into the HTTP request handler in app.py. Every command is authenticated
with the control bearer token before its path is resolved.
"""

import hmac
import json

import config
import dashboard
import loxone_export
import request_monitor
import scene_switch
import scenes
from hue_client import decode_json_document, state_payload, write_state


def parse_request_json(raw):
    """Reject ambiguous/non-standard JSON and fail safely on excessive nesting."""
    try:
        return decode_json_document(raw, strict=True)
    except RecursionError:
        raise ValueError('JSON nesting limit exceeded') from None


class ControlHandlerMixin:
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
