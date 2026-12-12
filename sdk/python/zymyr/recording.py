"""Bounded, server-owned evidence for the current control session."""
import math
from .feedback import evaluate

# Same freshness window as the backend's marker cache. The stored time is corrected by
# the reported age, so the rubric still pairs the observation with the pose at that moment.
# 0.1 s rejected every observation in slow SITL (15 Hz camera at ~0.2x real time).
MARKER_MAX_AGE = .5


class LessonRecording:
    def __init__(self):
        self.session = None
        self.samples = []
        self.markers = []
        self.broken = False
        self.commands = []
        self.issues = []
        self.photos = []

    def begin(self, session):
        self.session = session
        self.samples = []
        self.markers = []
        self.broken = False
        self.commands = []
        self.issues = []
        self.photos = []

    def invalidate(self, code):
        self.broken = True
        if code not in self.issues:
            self.issues.append(code)

    def sample(self, now, telemetry, max_age, failed=False, force=False):
        if self.session is None:
            return
        if failed:
            self.invalidate("MISSION_INTERRUPTED")
        valid = (telemetry.valid and 0 <= now-telemetry.received <= max_age
                 and all(math.isfinite(v) for v in telemetry.xyz))
        if not valid:
            self.invalidate("INVALID_TELEMETRY")
        if not math.isfinite(now):
            self.invalidate('INVALID_CLOCK')
            return
        if self.samples and now < self.samples[-1]['t']:
            self.invalidate('CLOCK_REVERSED')
            return
        if self.samples and now == self.samples[-1]['t']:
            return
        if self.samples and now-self.samples[-1]['t'] > .5:
            self.invalidate('SAMPLE_GAP')
        if not force and self.samples and now-self.samples[-1]['t'] < .1:
            return
        if len(self.samples) >= 10000:
            self.invalidate("SAMPLE_CAPACITY")
            return
        self.samples.append(dict(t=now,xyz=list(telemetry.xyz),valid=bool(valid),
                                 landed=telemetry.landed,armed=telemetry.armed))

    def observe(self, marker, now):
        if self.session is not None and len(self.markers) >= 1000:
            self.invalidate('MARKER_CAPACITY')
            return
        age = marker.get('age')
        if (self.session is not None and type(age) in (int,float)
                and math.isfinite(age) and 0 <= age <= MARKER_MAX_AGE and len(self.markers) < 1000):
            self.markers.append(dict(id=marker['id'],t=now-age))

    def photo(self, record, now):
        if self.session is None:
            return
        if len(self.photos) >= 200:
            self.invalidate("PHOTO_CAPACITY")
            return
        self.photos.append(dict(t=now-record.get("age", 0), name=record["name"],
                                position=record.get("position")))

    def report(self, lesson, language, complete):
        result = evaluate(lesson,dict(complete=complete and not self.broken,
                        samples=self.samples,markers=self.markers),language)
        result["evidence_issues"] = list(self.issues)
        return result

    def command(self, kind, data):
        if self.session is not None:
            if len(self.commands) < 400:
                self.commands.append(dict(event=kind, **data))
            else:
                self.invalidate("COMMAND_CAPACITY")

    def export(self):
        # No session credential is included. Replace nonfinite measurements for JSON.
        import json
        def clean(value):
            if isinstance(value, float) and not math.isfinite(value):
                return None
            if isinstance(value, dict):
                return {k: clean(v) for k,v in value.items()}
            if isinstance(value, (list,tuple)):
                return [clean(v) for v in value]
            return value
        return json.loads(json.dumps(clean(dict(samples=self.samples,markers=self.markers,
            commands=self.commands,photos=self.photos,broken=self.broken,issues=self.issues))))
