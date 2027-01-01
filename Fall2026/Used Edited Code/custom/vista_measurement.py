import csv
import re
import threading
from datetime import datetime
from pathlib import Path
from functools import wraps

import numpy as np
from scipy.spatial.transform import Rotation


def pick_point(clouds, origin, direction, size, right, down, forward):
    """Approximate square-splat picking; return an actual sample, not a ray point."""
    if size <= 0:
        return None, None
    origin = np.asarray(origin, dtype=np.float64)
    direction = np.asarray(direction, dtype=np.float64)
    norm = np.linalg.norm(direction)
    if not np.isfinite(norm) or norm == 0:
        return None, None
    direction = direction / norm
    denominator = direction @ forward
    if denominator <= 0:
        return None, None
    best, best_z, best_name = None, np.inf, None
    for name, (points, valid, source) in clouds:
        for start in range(0, len(points), 200_000):
            p = points[start:start + 200_000]
            q = p - origin
            z = q @ forward
            # Intersect the click ray with each sample's camera-facing plane.
            residual = q - (z / denominator)[:, None] * direction
            keep = (np.isfinite(p).all(axis=1) & (z > 0) & (z < best_z)
                    & (np.abs(residual @ right) <= size / 2)
                    & (np.abs(residual @ down) <= size / 2))
            if valid is not None:
                keep &= valid[start:start + len(p)]
            if source is not None:
                position, axis = source
                keep &= ((p - position) @ axis) > 1e-6
            indices = np.flatnonzero(keep)
            if len(indices):
                i = indices[np.argmin(z[indices])]
                best, best_z, best_name = p[i].astype(np.float64), z[i], name
    return best, best_name


def axes(camera):
    return Rotation.from_quat(np.roll(camera['wxyz'], -1)).as_matrix()


COLUMNS = ['timestamp', 'scene', 'organism_id', 'dimension', 'repeat', 'paused_frame', 'mode_A', 'mode_B',
           'A_x_m', 'A_y_m', 'A_z_m', 'B_x_m', 'B_y_m', 'B_z_m', 'estimated_m', 'notes']


class Measurement:
    def __init__(self):
        self.lock = threading.RLock()
        self.clients = {}
        self.clouds = {}
        self.ready = lambda: False
        self.frame = None
        self.modes = {}
        self.folder = Path(__file__).resolve().parent / 'measurements'
        self.scene = dict

    def guarded(self, fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            with self.lock:
                if fn.__name__ == 'update_scene':
                    self.frame = kwargs.get('frame_idx', args[0] if args else None)
                return fn(*args, **kwargs)
        return wrapper

    def clear(self):
        with self.lock:
            for state in self.clients.values():
                self._clear(state)

    def _clear(self, state):
        for handle in state['handles']:
            handle.remove()
        state['handles'].clear()
        state['points'].clear()
        state['modes'].clear()
        state['logged'] = False
        message = 'Select A' if state['toggle'].value else 'Off'
        if state['text'].value != message:
            state['text'].value = message

    def set_cloud(self, name, points=None, valid=None, source=None):
        with self.lock:
            self.clear()
            if points is None:
                self.clouds.pop(name, None)
            else:
                self.clouds[name] = (points, valid, source)
                if name == 'frame':
                    self.modes = {'frame': 'original' if source is not None else 'edited', 'static': 'static'}

    def reset(self):
        with self.lock:
            self.clear()
            self.clouds.clear()

    def install(self, server, scene, paused, size):
        self.ready = lambda: scene()['loaded'] and paused()
        self.scene = scene

        @server.on_client_connect
        def connect(client):
            toggle = client.gui.add_checkbox('Measurement mode', initial_value=False)
            text = client.gui.add_text('Measurement (first camera)', initial_value='Off', disabled=True)
            fields = dict(scene=client.gui.add_text('Scene', initial_value=self.scene_name()),
                          organism=client.gui.add_text('Organism ID', initial_value=''),
                          dimension=client.gui.add_dropdown('Dimension', ('length', 'width', 'height', 'distance', 'reference', 'other')),
                          notes=client.gui.add_text('Notes', initial_value=''))
            log = client.gui.add_button('Log measurement')
            state = dict(toggle=toggle, text=text, points=[], handles=[], modes=[], frame=None, fields=fields)

            @log.on_click
            def logged(_):
                with self.lock:
                    state['text'].value = self.log(state)
            with self.lock:
                self.clients[client.client_id] = state

            @toggle.on_update
            def changed(_):
                with self.lock:
                    self._clear(state)
                    if toggle.value:
                        @client.scene.on_pointer_event('click')
                        def clicked(event):
                            with self.lock:
                                if not toggle.value or not self.ready():
                                    return
                                self.click(client, state, event, scene(), size())
                    else:
                        client.scene.remove_pointer_callback()

        @server.on_client_disconnect
        def disconnect(client):
            with self.lock:
                self.clients.pop(client.client_id, None)

    def click(self, client, state, event, scene, size):
        if len(state['points']) == 2:
            self._clear(state)
            return
        if event.ray_origin is None or event.ray_direction is None:
            return
        camera = client.camera
        basis = axes({'wxyz': camera.wxyz})
        point, cloud = pick_point(self.clouds.items(), event.ray_origin, event.ray_direction,
                                  size, *basis.T)
        if point is None:
            state['text'].value = 'No surface hit; select ' + ('B' if state['points'] else 'A')
            return
        state['points'].append(point)
        state['modes'].append(self.modes.get(cloud, cloud))
        state['frame'] = self.frame
        first = state['first'] = scene['cameras'][0]
        xyz = [(p - first['position']) @ axes(first) for p in state['points']]
        name = 'AB'[len(xyz) - 1]
        color = (40, 220, 100) if name == 'A' else (60, 160, 255)
        prefix = '/measurement/' + name
        handles = state['handles']
        handles.append(client.scene.add_icosphere(prefix, radius=max(size, 0.001),
                       color=color, position=point, subdivisions=1))
        fmt = lambda p: '(' + ', '.join(f'{v:.4f}' for v in p) + ')'
        handles.append(client.scene.add_label(prefix + '_label', name + ' ' + fmt(xyz[-1]) + ' m (est.)',
                       position=point, depth_test=False))
        state['text'].value = 'A ' + fmt(xyz[0]) + ' m (est.); select B'
        if len(xyz) == 2:
            a, b = state['points']
            length = np.linalg.norm(xyz[1] - xyz[0])
            label = f'{length:.4f} m (est.)'
            if length > 0:
                handles.append(client.scene.add_line_segments('/measurement/AB',
                               points=np.array([[a, b]]), colors=(255, 220, 0),
                               thickness=2, thickness_units='screen'))
            handles.append(client.scene.add_label('/measurement/length', label,
                           position=(a + b) / 2, depth_test=False))
            state['text'].value = f'A {fmt(xyz[0])}; B {fmt(xyz[1])}; AB {label}; click to clear'

    def scene_name(self):
        """Video name from the loaded folder, e.g. results/single/top/recon_and_seg -> top."""
        folders = [Path(v) for v in self.scene().values() if isinstance(v, str) and Path(v).is_dir()]
        if not folders:
            return ''
        folder = folders[0].resolve()
        return folder.parent.name if folder.name == 'recon_and_seg' else folder.name

    def log(self, state):
        """Append the current A-B pair to the CSV; only on explicit button press."""
        if len(state['points']) != 2:
            return 'Pick A and B before logging'
        if state.get('logged'):
            return 'Already logged; click to clear and pick a new pair'
        f = {k: str(v.value).strip() for k, v in state['fields'].items()}
        if not f['organism']:
            return 'Enter an Organism ID before logging'
        if not f['scene']:
            f['scene'] = state['fields']['scene'].value = self.scene_name()
        if not f['scene']:
            return 'Enter a Scene name before logging'
        path = self.folder / (re.sub(r'[^\w.-]+', '_', f['scene']) + '.csv')
        first = state['first']
        a, b = [(p - first['position']) @ axes(first) for p in state['points']]
        self.folder.mkdir(parents=True, exist_ok=True)
        rows = list(csv.DictReader(open(path, newline=''))) if path.exists() else []
        repeat = 1 + sum(r['scene'] == f['scene'] and r['organism_id'] == f['organism']
                         and r['dimension'] == f['dimension'] for r in rows)
        row = [datetime.now().isoformat(timespec='seconds'), f['scene'], f['organism'], f['dimension'], repeat,
               state['frame'], *state['modes'], *(f'{v:.6f}' for v in (*a, *b)),
               f'{np.linalg.norm(b - a):.6f}', f['notes']]
        with open(path, 'a', newline='') as out:
            writer = csv.writer(out)
            if not rows:
                writer.writerow(COLUMNS)
            writer.writerow(row)
        state['logged'] = True
        return f"Logged to {path.name}: {f['organism']} {f['dimension']} #{repeat}: {np.linalg.norm(b - a):.4f} m (est.)"


measurement = Measurement()
