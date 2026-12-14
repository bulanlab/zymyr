"""Read-only lesson feedback from an adapter's confirmed observations.

This module never controls an aircraft. Evidence is not student self-report;
production adapters and independent SITL validation remain required.
"""
import math

MESSAGES = {
    'unknown': ('Деректер жеткіліксіз. Журнал мен байланысты тексер.', 'Недостаточно данных. Проверь журнал и связь.', 'Insufficient evidence. Check the log and connection.'),
    'takeoff': ('0,8 м биіктікке көтерілу расталмады.', 'Подъём на 0,8 м не подтверждён.', 'Takeoff to 0.8 m has not been confirmed.'),
    'square': ('Шаршының келесі нүктесін тексер.', 'Проверь следующую точку квадрата.', 'Check the next square waypoint.'),
    'marker': ('Нысана маркері және оның үстіне қону расталмады.', 'Наблюдение целевой метки и посадка над ней не подтверждены.', 'Target marker observation and landing over it are not confirmed.'),
    'landing': ('Қону мен моторлардың өшуін растауды күт.', 'Дождись подтверждения посадки и снятия с охраны.', 'Wait for confirmed landing and disarming.'),
    'patrol': ('Патрульдің келесі бұрышын тексер (екі айналым).', 'Проверь следующий угол патруля (нужно два круга).', 'Check the next patrol corner (two laps are required).'),
    'tour': ('1 және 2 маркерлерді ретімен үстінен көріп, бастапқы нүктеге қон.', 'Увидь метки 1 и 2 по порядку, находясь над ними, и сядь в точке старта.', 'See markers 1 and 2 in order while above them, then land at the start.'),
    'passed': ('Сабақ шарттары журнал бойынша орындалды.', 'Условия урока выполнены по журналу.', 'Lesson criteria are satisfied by the evidence.'),
}


LESSONS = ('01_first_takeoff', '02_square', '03_find_marker', '04_patrol', '05_marker_tour')
PATROL = ((.6, 0, .8), (.6, -.6, .8), (0, -.6, .8), (0, 0, .8)) * 2
TOUR = ((1, (.6, .6)), (2, (-.6, .6)))


def evaluate(lesson, evidence, language='ru'):
    """Evaluate one complete run; invalid/incomplete evidence is unassessable.

Evidence: complete bool; samples ordered by strictly increasing t (seconds),
    xyz ENU metres, valid/landed/armed booleans; markers list of {id,t}.
Samples must be <=0.5 s apart. This does not prove between-sample behaviour.
Marker lesson uses fixture ID 1 at (0.6,0.6); callers cannot override the rubric.
"""
    if lesson not in LESSONS:
        raise ValueError('Unknown lesson')
    if language not in ('kk', 'ru', 'en'):
        raise ValueError('Unknown language')
    def result(code, status='incomplete', **details):
        return dict(status=status, code=code, message=MESSAGES[code][('kk','ru','en').index(language)], **details)
    def number(v):
        return type(v) in (int, float) and math.isfinite(v)
    try:
        samples = evidence['samples']
        if evidence['complete'] is not True or not isinstance(samples, list) or len(samples) < 2:
            return result('unknown', 'unassessable')
        previous = None
        for s in samples:
            if (not number(s['t']) or len(s['xyz']) != 3 or not all(number(v) for v in s['xyz'])
                    or s['valid'] is not True or any(type(s[k]) is not bool for k in ('landed','armed'))):
                return result('unknown', 'unassessable')
            if previous is not None and not 0 < s['t'] - previous <= .5:
                return result('unknown', 'unassessable')
            previous = s['t']
        start, end = samples[0], samples[-1]
        if not start['landed'] or start['armed']:
            return result('unknown', 'unassessable')
        def near(s, target):
            return math.dist(s['xyz'], target) <= .12
        airborne = [s for s in samples if not s['landed'] and s['armed']]
        # takeoff() climbs straight up from where the aircraft stands; a landing a few
        # centimetres off the launch tag must not move the takeoff check off-vertical.
        takeoff = next((s for s in airborne if near(s, (start['xyz'][0], start['xyz'][1], .8))), None)
        if takeoff is None:
            return result('takeoff')
        if lesson == '02_square':
            targets = ((.6,0,.8),(.6,.6,.8),(0,.6,.8),(0,0,.8))
            reached = 0
            for s in airborne:
                if s['t'] > takeoff['t'] and near(s, targets[reached]):
                    reached += 1
                    if reached == len(targets):
                        break
            if reached != 4:
                return result('square', reached=reached, required=4)
        if lesson == '04_patrol':
            reached = 0
            for s in airborne:
                if s['t'] > takeoff['t'] and near(s, PATROL[reached]):
                    reached += 1
                    if reached == len(PATROL):
                        break
            if reached != len(PATROL):
                return result('patrol', reached=reached, required=len(PATROL))
        if lesson == '05_marker_tour':
            markers = evidence['markers']
            if not isinstance(markers, list):
                return result('unknown', 'unassessable')
            for m in markers:
                if type(m['id']) is not int or not number(m['t']) or not start['t'] <= m['t'] <= end['t']:
                    return result('unknown', 'unassessable')
            after = takeoff['t']
            for marker_id, (x, y) in TOUR:
                seen = next((m['t'] for m in sorted(markers, key=lambda m: m['t']) if m['id'] == marker_id and m['t'] > after
                             and any(abs(s['t'] - m['t']) <= .1 and near(s, (x, y, .8)) for s in airborne)), None)
                if seen is None:
                    return result('tour', seen=marker_id - 1)
                after = seen
            if math.dist(end['xyz'][:2], start['xyz'][:2]) > .12:
                return result('tour', seen=2)
        if lesson == '03_find_marker':
            markers = evidence['markers']
            if not isinstance(markers, list):
                return result('unknown', 'unassessable')
            seen = False
            for m in markers:
                if type(m['id']) is not int or not number(m['t']) or not start['t'] <= m['t'] <= end['t']:
                    return result('unknown', 'unassessable')
                if m['id'] == 1 and any(s['t'] > takeoff['t'] and abs(s['t']-m['t']) <= .1 and near(s,(.6,.6,.8)) for s in airborne):
                    seen = True
            if not seen or math.dist(end['xyz'][:2], (.6,.6)) > .12:
                return result('marker')
        # Map z is measured from the marker plane: a grounded body rests ~0.22 m above it
        # in SITL. Compare the final height with the grounded start, not with zero.
        if not end['landed'] or end['armed'] or abs(end['xyz'][2] - start['xyz'][2]) > .12:
            return result('landing')
        return result('passed', 'passed')
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return result('unknown', 'unassessable')


def main():
    """Review an adapter-produced JSON log without connecting to the aircraft."""
    import argparse
    import json
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lesson', choices=list(LESSONS))
    parser.add_argument('evidence', type=Path)
    parser.add_argument('--language', choices=['kk','ru','en'], default='ru')
    args = parser.parse_args()
    output = evaluate(args.lesson, json.loads(args.evidence.read_text()), args.language)
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0 if output['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
