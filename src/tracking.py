"""Frame-local evidence and short-lived participant tracks. No face recognition."""
from dataclasses import dataclass, field
from functools import lru_cache
from math import dist, hypot
from .gestures import HandResolver

MAX_PARTICIPANTS = 3
TRACK_GRACE_MS = 750


def center(box):
    return ((box[0]+box[2])/2, (box[1]+box[3])/2)


def span(box):
    return max(1, box[2]-box[0], box[3]-box[1])


def match(costs):
    """Minimum-cost one-to-one assignment, preferring more plausible matches."""
    # Avoid exponential work on crowded frames outside the supported pose budget.
    if len(costs)>8 or (costs and len(costs[0])>8):
        result = {}
        pairs = sorted((cost,i,j) for i,row in enumerate(costs)
                       for j,cost in enumerate(row) if cost is not None)
        for _,i,j in pairs:
            if i not in result and j not in result.values():
                result[i] = j
        return result

    @lru_cache(None)
    def solve(row, used):
        if row == len(costs):
            return 0, 0., ()
        choices = [solve(row+1, used)]
        for col, cost in enumerate(costs[row]):
            if cost is None or used & (1 << col):
                continue
            count, total, pairs = solve(row+1, used | (1 << col))
            choices.append((count-1, total+cost, ((row,col),)+pairs))
        return min(choices)
    return dict(solve(0,0)[2])


@dataclass
class Track:
    box: tuple
    seen: int
    generation: int
    velocity: tuple = (0.,0.)
    resolver: HandResolver = field(default_factory=HandResolver)
    wrists: dict = field(default_factory=dict)

    def cost(self, box, now):
        elapsed = min(300, now-self.seen)
        predicted = tuple(c + v*elapsed for c,v in zip(center(self.box),self.velocity))
        size = max(span(box),span(self.box))
        delta = dist(predicted,center(box))/size
        scale = abs(span(box)-span(self.box))/size
        if delta > 1.15 + elapsed/500 or scale > .6:
            return None
        return delta + .45*scale

    def observe(self, box, now):
        elapsed = max(16, now-self.seen)
        self.velocity = tuple(.45*v+.55*(new-old)/elapsed for v,old,new in
                              zip(self.velocity,center(self.box),center(box)))
        self.box = box
        self.seen = now


def pose_points(landmarks, width, height):
    """Return a head anchor, visible wrist positions and shoulder span in pixels."""
    if len(landmarks) < 17:
        return None
    def point(i):
        p = landmarks[i]
        return p.x*width,p.y*height
    def visible(i):
        p = landmarks[i]
        return (p.visibility or 0) >= .45 and (p.presence is None or p.presence >= .45)
    if not visible(0) or not (visible(11) or visible(12)):
        return None
    wrists = [point(i) for i in (15,16) if visible(i)]
    return point(0), wrists, max(24.,dist(point(11),point(12)))


class ParticipantTracker:
    def __init__(self):
        self.tracks = {}
        self.generation = 0
        self.solo = HandResolver()

    def update(self, boxes, poses, now):
        """Keep missing participants reserved briefly and recycle the lowest free ID."""
        self.tracks = {k:t for k,t in self.tracks.items() if now-t.seen <= TRACK_GRACE_MS}
        # Suppress false face detections centered on a visible wrist below a head.
        def on_wrist(box):
            c, size = center(box), span(box)
            if any(dist(c,nose) < .95*size for nose,_,_ in poses):
                return False
            return any(dist(c,wrist)<.48*size and c[1]-nose[1]>.8*size
                       for nose,wrists,_ in poses for wrist in wrists)
        boxes = sorted((b for b in boxes if not on_wrist(b)),key=center)
        face_count = len(boxes)
        # Match noses to actual detections first. A reliable pose can bridge a lost face.
        costs = []
        for box in boxes:
            relative = [dist(center(box),nose)/span(box) for nose,_,_ in poses]
            costs.append([d if d < .95 else None for d in relative])
        pose_ids = match(costs)
        for i,(nose,wrists,shoulders) in enumerate(poses):
            if i in pose_ids.values() or any(dist(nose,center(b)) < 1.1*span(b) for b in boxes):
                continue
            x,y = nose
            radius = max(10.,shoulders*.24)
            pose_ids[len(boxes)] = i
            boxes.append((x-radius,y-radius,x+radius,y+radius))

        old = sorted(self.tracks)
        assignment = match([[self.tracks[k].cost(box,now) for k in old] for box in boxes])
        visible, anchors = {}, {}
        for row,box in enumerate(boxes):
            if row in assignment:
                uid = old[assignment[row]]
                self.tracks[uid].observe(box,now)
            else:
                uid = 1
                while uid in self.tracks:
                    uid += 1
                self.generation += 1
                self.tracks[uid] = Track(box,now,self.generation)
            if row < face_count:
                visible[uid] = box
            anchors[uid] = poses[pose_ids[row]][1] if row in pose_ids else []
        return visible, anchors

    def owner(self, hand, anchors, width, height, now):
        """Prefer measured wrist positions. Never guess across a close boundary."""
        wrist = hand.points[0][0]*width, hand.points[0][1]*height
        if len(self.tracks) <= 1:
            return next(iter(anchors), None)
        candidates = []
        for uid,points in anchors.items():
            track = self.tracks[uid]
            radius = max(.035*width, min(.12*width, .65*span(track.box)))
            for point in points:
                distance = dist(wrist, point)
                if distance < radius:
                    candidates.append((distance,uid))
        if candidates:
            distance,uid = min(candidates)
            if any(k != uid and d-distance < .035*width for d,k in candidates):
                return None
            return uid
        # A partial upper body may not yield pose wrists. Restrict fallback to
        # isolated, clearly separated people or a recent continuous wrist track.
        nearby = []
        for uid in anchors:
            track = self.tracks[uid]
            x,y = center(track.box)
            size = span(track.box)
            dx,dy = abs(wrist[0]-x),abs(wrist[1]-y)
            distance = hypot(dx,dy*.4)
            if any(now-at <= 220 and dist(wrist,p) < .055*width for at,p in track.wrists.values()):
                distance *= .55
            nearby.append((distance,uid,dx,dy,size))
        if len(nearby) < 2:
            return None
        nearby.sort()
        distance,uid,dx,dy,size = nearby[0]
        if dx > 1.65*size or dy > 3.6*size or nearby[1][0]-distance < max(.07*width,.5*size):
            return None
        return uid

    def hands(self, raw, anchors, width, height, now):
        grouped = {uid:[] for uid in anchors}
        if not self.tracks:
            grouped[0] = []
        uncertain = len(anchors) != len(self.tracks)
        display = []
        for hand in raw:
            if hand is None:
                uncertain = True
                continue
            uid = self.owner(hand,anchors,width,height,now) if self.tracks else 0
            if uid is None:
                display.append((None,hand))
                uncertain = True
            else:
                grouped[uid].append(hand)
        by_person = {}
        for uid,observations in grouped.items():
            track = self.tracks.get(uid)
            resolver = track.resolver if track else self.solo
            hands = list(resolver.resolve(observations))
            if len(observations) > 2:
                uncertain = True
            gestures = by_person[uid] = {}
            for hand in hands:
                display.append((uid,hand))
                xs,ys,_ = zip(*hand.points)
                if (hand.side == "UNKNOWN" or hand.gesture == "UNKNOWN" or
                    max(hand.scores.values(),default=0) < .48 or hand.size < .08 or
                    min(max(xs)-min(xs),max(ys)-min(ys)) < .018):
                    uncertain = True
                    continue
                gestures[hand.side] = hand.gesture
                if track:
                    track.wrists[hand.side] = now,(hand.points[0][0]*width,hand.points[0][1]*height)
        return display, by_person, uncertain


def consensus(gestures, uncertain=False):
    """A group must agree on both the gesture and the participating hand(s)."""
    if not gestures:
        return {}
    first = next(iter(gestures.values()))
    if len(gestures) == 1 and not uncertain:
        return first
    if uncertain or len(set(first.values())) != 1 or any(g != first for g in gestures.values()):
        return {}
    return first
