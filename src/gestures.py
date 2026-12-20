"""Pure geometry, hand identity and gesture state machine."""
from __future__ import annotations
from dataclasses import dataclass
from math import dist
import time

@dataclass(frozen=True)
class Hand:
    points: tuple
    scores: dict
    gesture: str
    center: tuple
    size: float
    side: str = "UNKNOWN"

def _point(p):
    return (p.x, p.y, p.z) if hasattr(p, "x") else tuple(p)

def classify_mask(thumb, fingers):
    count = sum(fingers)
    if count == 4:
        return "OPEN_PALM" if thumb else "FOUR"
    if count == 0:
        return "THUMB_UP" if thumb else "FIST"
    if count == 1 and fingers[3]:
        return "PINKY"
    return {1:"ONE",2:"PEACE",3:"THREE"}[count]

def detect_gesture(landmarks, aspect=1.0):
    if len(landmarks) != 21:
        return "UNKNOWN"
    # Both axes use width units; MediaPipe z is scaled like x.
    p = [(x, y / max(aspect, .01), z) for x,y,z in map(_point, landmarks)]
    palm = max(dist(p[0],p[9]), dist(p[5],p[17]), 1e-8)
    if palm < 1e-6:
        return "UNKNOWN"
    fingers = tuple(dist(p[0],p[tip]) > 1.13 * dist(p[0],p[pip]) for tip,pip in ((8,6),(12,10),(16,14),(20,18)))
    # Relative extension against palm size instead of absolute image-space threshold.
    thumb = dist(p[4],p[5]) - dist(p[3],p[5]) > .12 * palm
    return classify_mask(thumb, fingers)

def make_hand(points, categories, aspect=1.0):
    if len(points) != 21:
        return None
    pts = tuple(_point(p) for p in points)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    scores = {}
    for category in categories:
        side = str(getattr(category, "category_name", "") or getattr(category, "display_name", "")).upper()
        if side in ("LEFT","RIGHT"):
            scores[side] = max(0., min(1., float(category.score)))
    if len(scores)==1:
        side = next(iter(scores))
        scores["LEFT" if side=="RIGHT" else "RIGHT"] = 1.-scores[side]
    return Hand(pts,scores,detect_gesture(pts,aspect),((min(xs)+max(xs))/2,(min(ys)+max(ys))/2),max(max(xs)-min(xs),max(ys)-min(ys)))

class HandResolver:
    """Deduplicate overlapping detections, use one-to-one side assignment.

    Contradictory high confidence without identity history is kept UNKNOWN
    rather than activating the wrong hand's command.
    """
    def __init__(self):
        self.previous = {}

    def reset(self):
        self.previous.clear()

    def resolve(self, hands):
        ordered = sorted((h for h in hands if h is not None),key=lambda h:max(h.scores.values(),default=0),reverse=True)
        unique = []
        for hand in ordered:
            if not any(dist(hand.center, other.center) < .20 * min(hand.size,other.size) for other in unique):
                unique.append(hand)
        unique = unique[:2]
        assigned = {}
        # Strongest predictions first; historical proximity can resolve a conflicting weaker prediction.
        for hand in unique:
            side = max(hand.scores, key=hand.scores.get) if hand.scores else "UNKNOWN"
            if side in assigned or hand.scores.get(side,0)<.50:
                alternate = "RIGHT" if side=="LEFT" else "LEFT"
                prev = self.previous.get(alternate)
                close_history = prev is not None and dist(hand.center,prev) < max(.10,hand.size*.65)
                if alternate not in assigned and (hand.scores.get(alternate,0)>=.48 or close_history):
                    side=alternate
                else:
                    side="UNKNOWN"
            if side!="UNKNOWN":
                assigned[side]=hand
            yield Hand(hand.points,hand.scores,hand.gesture,hand.center,hand.size,side)
        self.previous={side:h.center for side,h in assigned.items()}

class GestureEngine:
    def __init__(self, clock=time.monotonic, max_gap=.25):
        self.clock=clock
        self.max_gap=max_gap
        self.reset()

    def reset(self):
        self.group=()
        self.group_latch=None
        self.neutral_since=None
        self.since={}
        self.fired=set()
        self.last_actions={}
        self.last_frame=None
        self.armed=False

    def interrupt(self):
        """Clear continuity, preserving cooldown within a running session."""
        self.since.clear()
        self.fired.clear()
        self.last_frame=None
        self.armed=False

    @staticmethod
    def valid(binding):
        return (binding.get("action") in ("key","text","url","script")
                and isinstance(binding.get("target"),str) and bool(binding["target"].strip()))

    def update(self, detected, bindings, cooldown, enabled=True, present=None, now=None, group=(), tracking_gap=False):
        now=self.clock() if now is None else now
        if group != self.group:
            self.since.clear()
            self.group=group
        if tracking_gap:
            # Missing participants cannot contribute to a hold or count as a release.
            self.since.clear()
            self.neutral_since=None
            self.last_frame=now
            return []
        if not enabled:
            self.interrupt()
            return []
        if self.last_frame is not None and (now < self.last_frame or now-self.last_frame>self.max_gap):
            self.interrupt()
        self.last_frame=now
        if present is None:
            present=bool(detected)
        if present:
            self.neutral_since=None
        elif self.neutral_since is None:
            self.neutral_since=now
        elif now-self.neutral_since >= .30:
            self.group_latch=None
        # Re-arm only after a genuinely neutral frame (no hands), including after disconnect/reconfigure.
        if not self.armed:
            if not present:
                self.armed=True
            return []
        keys=[f"{side}:{g}" for side,g in detected.items() if side in ("LEFT","RIGHT") and g!="UNKNOWN"]
        if set(detected)=={"LEFT","RIGHT"} and detected["LEFT"]==detected["RIGHT"]!="UNKNOWN":
            both="BOTH:"+detected["LEFT"]
            if self.valid(bindings.get(both,{})):
                keys=[both]
        keys=[k for k in keys if self.valid(bindings.get(k,{}))]
        if len(group)>1:
            # BOTH takes priority. With two separate bindings, emit one deterministic action.
            keys=sorted(keys)[:1]
        for k in (set(self.since)|self.fired)-set(keys):
            self.since.pop(k,None); self.fired.discard(k)
        events=[]
        for key in keys:
            binding=bindings[key]
            self.since.setdefault(key,now)
            if self.group_latch==key or key in self.fired or now-self.since[key]<binding["hold_seconds"]:
                continue
            if now-self.last_actions.get(key,float("-inf"))<cooldown:
                continue
            self.fired.add(key)
            self.group_latch=key if len(group)>1 else None
            self.last_actions[key]=now
            events.append((key,dict(binding)))
        return events
