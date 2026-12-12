"""Bounded Blockly mission compiler. Generated Python is exported, never eval'd."""
from .core import FlightError, Limits, finite


def compile_mission(steps, limits=None):
    limits = limits or Limits()
    if not isinstance(steps, list) or not 2 <= len(steps) <= 100:
        raise FlightError('MISSION_SIZE', 'Use 2 to 100 commands')
    normalized, lines = [], ['from zymyr import Drone', '', 'with Drone() as drone:']
    for index, step in enumerate(steps):
        try:
            if not isinstance(step, dict) or not isinstance(step.get('action'), str):
                raise FlightError('MISSION_FORMAT', 'Expected a command object')
            action = step['action']
            fields = {'takeoff': {'z'}, 'land': set(), 'navigate': {'x','y','z','speed'},
                      'find_marker': {'id'}, 'set_yaw': {'yaw'}, 'set_led': {'color'}, 'photo': set()}.get(action)
            if fields is None or set(step) != fields | {'action'}:
                raise FlightError('MISSION_FORMAT', 'Unknown command or fields')
            if (index == 0) != (action == 'takeoff') or (index == len(steps)-1) != (action == 'land'):
                raise FlightError('MISSION_ORDER', 'Start with takeoff and finish with land exactly once')
            args = {key: finite(step[key], key) for key in sorted(fields) if key != 'color'}
            if action == 'takeoff' and not .3 <= args['z'] <= limits.height:
                raise FlightError('HEIGHT', 'Takeoff height outside limits')
            if action == 'navigate':
                limits.point((args['x'], args['y'], args['z']))
                if args['z'] < .3 or not 0 < args['speed'] <= limits.speed:
                    raise FlightError('MISSION_LIMIT', 'Use navigation height >= 0.3 m and allowed speed')
            if action == 'find_marker':
                if type(step['id']) is not int or not 0 <= step['id'] < 50:
                    raise FlightError('MARKER_ID', 'Use an integer marker ID from 0 to 49')
                args['id'] = step['id']
            if action == 'set_led':
                if step['color'] not in ('red', 'green', 'blue', 'white', 'off'):
                    raise FlightError('COLOR', 'Unsupported LED color')
                args['color'] = step['color']
            normalized.append(dict(action=action, **args))
            text = ', '.join(f'{key}={value!r}' for key, value in args.items())
            lines.append(f'    drone.{action}({text})')
        except FlightError as error:
            error.step_index = index
            raise
    return dict(steps=normalized, python='\n'.join(lines)+'\n',
                note='Static command validation; runtime preflight and limits still apply')
