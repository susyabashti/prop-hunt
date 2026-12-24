// Inspect choreography. Each track is a list of [seconds, value]; values ease in and out.
const ease = t => t * t * t * (t * (t * 6 - 15) + 10);
const at = (track, t) => {
  if (!track) return 0; let i = track.findIndex(k => k[0] > t);
  if (i < 0) return track[track.length - 1][1]; if (i === 0) return track[0][1];
  const [a, u] = track[i - 1], [b, v] = track[i]; return u + (v - u) * ease((t - a) / (b - a));
};

// The part you rack on each weapon, and how far it travels in metres.
const RACK = { mp5: ['bolt', .012], 'm4a1-s': ['bolt', .02], 'ak-47': ['bolt', .022], 'remington-870': ['pump', .062], 'desert-eagle': ['slide', .034] };
const PULL = [[3.55, 0], [3.8, 1], [3.98, 1], [4.04, 0]];
const DROP = [[1.0, 0], [1.25, 1], [1.7, 1], [1.95, 0]];

const TURN = {
  gun: { length: 5.4, yaw: [[0, 0], [.7, 30], [2.0, 38], [2.9, 196], [4.1, 206], [5.3, 360]], pitch: [[0, 0], [.8, 12], [2.1, 8], [2.9, -4], [4.1, 12], [5.3, 0]], zoom: [[0, 1], [.8, .98], [4.1, .98], [5.3, 1]] },
  karambit: { length: 4.2, spin: [[0, 0], [1.3, -720], [1.7, -720], [2.4, -720], [3.7, -1440], [4.1, -1440]], yaw: [[1.4, 0], [2.0, 34], [2.5, 34], [3.0, 0]], zoom: [[0, 1], [.35, .5], [1.2, .5], [1.7, 1.12], [2.4, 1.12], [2.8, .5], [3.6, .5], [4.1, 1]],
    x: [[0, 0], [.35, .38], [1.2, .38], [1.7, 0], [2.4, 0], [2.8, .38], [3.6, .38], [4.1, 0]], y: [[0, 0], [.35, .3], [1.2, .3], [1.7, 0], [2.4, 0], [2.8, .3], [3.6, .3], [4.1, 0]] },
  mallet: { length: 3.6, spin: [[0, 0], [1.2, 360], [1.5, 360]], yaw: [[1.4, 0], [3.4, 360]], zoom: [[0, 1], [1.4, 1.1], [3.4, 1]] },
};
const HOLD = {
  gun: { length: 5.4, yaw: [[0, 0], [.7, 58], [2.3, 66], [3.1, -46], [4.3, -54], [5.3, 0]], roll: [[0, 0], [.7, -10], [2.3, -20], [3.1, 16], [4.3, 26], [5.3, 0]], pitch: [[0, 0], [.7, 10], [2.3, 4], [3.1, 8], [4.3, 14], [5.3, 0]],
    x: [[0, 0], [.7, -.05], [2.3, -.05], [3.1, -.16], [4.3, -.15], [5.3, 0]], y: [[0, 0], [.7, .05], [4.3, .06], [5.3, 0]], z: [[0, 0], [.7, -.16], [4.3, -.16], [5.3, 0]] },
  karambit: { length: 4.2, yaw: [[0, 0], [.5, 70], [3.6, 70], [4.1, 0]], spin: [[.4, 0], [1.7, -720], [2.4, -720], [3.6, -1440], [4.2, -1440]], x: [[0, 0], [.5, -.08], [3.6, -.08], [4.1, 0]], y: [[0, 0], [.5, .08], [3.6, .08], [4.1, 0]], z: [[0, 0], [.5, -.06], [3.6, -.06], [4.1, 0]] },
  mallet: { length: 3.6, yaw: [[0, 0], [.5, 60], [3.0, 80], [3.5, 0]], spin: [[.4, 0], [1.6, 360], [3.6, 360]], x: [[0, 0], [.5, -.08], [3.0, -.08], [3.5, 0]], y: [[0, 0], [.5, .03], [3.0, .03], [3.5, 0]], z: [[0, 0], [.5, -.12], [3.0, -.12], [3.5, 0]] },
};

// Returns what to add to the resting pose at time t, or null once the move is over.
export function inspect(id, t, held) {
  const T = (held ? HOLD : TURN)[id === 'karambit' || id === 'mallet' ? id : 'gun']; if (t >= T.length) return null;
  const out = { yaw: at(T.yaw, t), pitch: at(T.pitch, t), roll: at(T.roll, t), spin: at(T.spin, t), x: at(T.x, t), y: at(T.y, t), z: at(T.z, t), zoom: T.zoom ? at(T.zoom, t) : 1, move: {} };
  if (RACK[id]) {
    const [part, by] = RACK[id]; out.move[part] = [0, 0, -by * at(PULL, t)];
    if (id === 'remington-870') out.move.bolt = [0, 0, -.03 * at(PULL, t)]; else out.move.magazine = [0, -.05 * at(DROP, t), 0];
  }
  return out;
}
