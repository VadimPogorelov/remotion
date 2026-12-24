import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  interpolate,
  spring,
  useCurrentFrame,
} from 'remotion';
import config from './config.json';

type Scene = {
  id: string;
  t: number;
  dur: number;
  kicker?: string;
  title?: string;
  body?: string;
  sub?: string;
  img?: string;
  formula?: boolean;
};

const {scenes} = config as {scenes: Scene[]};
const FPS = 30;
const W = 1080;
const H = 1920;

const BG: React.CSSProperties = {
  background: 'linear-gradient(180deg, rgb(10,22,58) 0%, rgb(3,9,28) 100%)',
};

const SlopeDiagram: React.FC = () => {
  const cyan = '#5fd0ff';
  const light = '#e4eeff';
  const gray = '#afbed7';
  const red = '#eb5f5f';
  const green = '#96f0b9';
  const x0 = 90, y0 = 470, w = W - 180, h = 620;
  const ySight = y0 + 150;
  const yGA = y0 + h - 80, yGB = yGA + 120;
  const xA = x0 + 175, xB = x0 + w - 175;
  const xM = (xA + xB) / 2;
  const rodTop = y0 + 25;
  const ticks = (yg: number) => {
    const arr: number[] = [];
    for (let ty = rodTop + 22; ty < yg; ty += 28) arr.push(ty);
    return arr;
  };
  return (
    <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0}}>
      <line x1={x0 + 40} y1={yGA} x2={x0 + w - 40} y2={yGA} stroke={gray} strokeWidth={3} />
      <line x1={x0 + 40} y1={yGB} x2={x0 + w - 40} y2={yGB} stroke={gray} strokeWidth={3} />
      {[yGA, yGB].map((yg, i) => (
        <g key={i}>
          <line x1={i === 0 ? xA : xB} y1={rodTop} x2={i === 0 ? xA : xB} y2={yg} stroke={gray} strokeWidth={9} />
          {ticks(yg).map((ty, j) => (
            <line key={j} x1={(i === 0 ? xA : xB) - 15} y1={ty} x2={(i === 0 ? xA : xB) + 15} y2={ty} stroke={red} strokeWidth={3} />
          ))}
        </g>
      ))}
      <rect x={xA - 22} y={ySight} width={44} height={yGA - ySight} fill="rgba(95,208,255,0.28)" />
      <rect x={xB - 22} y={ySight} width={44} height={yGB - ySight} fill="rgba(95,208,255,0.28)" />
      <line x1={xA - 35} y1={ySight} x2={xB + 35} y2={ySight} stroke={cyan} strokeWidth={3} strokeDasharray="16 10" />
      {[xA, xB].map((x, i) => (
        <g key={i}>
          <line x1={x - 17} y1={ySight - 17} x2={x + 17} y2={ySight + 17} stroke={cyan} strokeWidth={3} />
          <line x1={x - 17} y1={ySight + 17} x2={x + 17} y2={ySight - 17} stroke={cyan} strokeWidth={3} />
        </g>
      ))}
      <line x1={xM} y1={yGA} x2={xM} y2={yGB} stroke={cyan} strokeWidth={4} markerStart="url(#ah)" markerEnd="url(#ah)" />
      <text x={xM + 40} y={(yGA + yGB) / 2} fill={light} fontSize={30} fontFamily="sans-serif" dominantBaseline="middle">Δh = h₁ − h₂</text>
      <text x={xA - 60} y={(ySight + yGA) / 2} fill={light} fontSize={34} fontFamily="sans-serif" textAnchor="middle" dominantBaseline="middle">h₁</text>
      <text x={xB + 60} y={(ySight + yGB) / 2} fill={light} fontSize={34} fontFamily="sans-serif" textAnchor="middle" dominantBaseline="middle">h₂</text>
      <line x1={xA} y1={y0 + h - 20} x2={xB} y2={y0 + h - 20} stroke={light} strokeWidth={3} markerStart="url(#ah)" markerEnd="url(#ah)" />
      <text x={xM} y={y0 + h - 48} fill={light} fontSize={30} fontFamily="sans-serif" textAnchor="middle">L — расстояние</text>
      <line x1={xA} y1={yGA - 8} x2={xB} y2={yGB - 8} stroke={green} strokeWidth={5} markerEnd="url(#ag)" />
      <text x={xM} y={(yGA + yGB) / 2 - 55} fill={green} fontSize={34} fontFamily="sans-serif" textAnchor="middle">уклон i = Δh / L</text>
      <defs>
        <marker id="ah" markerWidth="12" markerHeight="12" refX="6" refY="6" orient="auto">
          <path d="M2,2 L10,6 L2,10 Z" fill={light} />
        </marker>
        <marker id="ag" markerWidth="12" markerHeight="12" refX="6" refY="6" orient="auto">
          <path d="M2,2 L10,6 L2,10 Z" fill={green} />
        </marker>
      </defs>
    </svg>
  );
};

const SceneView: React.FC<{scene: Scene}> = ({scene}) => {
  const frame = useCurrentFrame();
  const fade = interpolate(frame, [0, 14], [0, 1], {extrapolateRight: 'clamp'});
  const lift = interpolate(frame, [0, 16], [40, 0], {extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{...BG, opacity: fade, justifyContent: 'center', alignItems: 'center'}}>
      <AbsoluteFill style={{transform: `translateY(${lift}px)`, color: 'white'}}>
        {scene.img && (
          <Img
            src={`assets/${scene.img}`}
            style={{
              position: 'absolute',
              top: 500, left: 90, width: 900, height: 700, objectFit: 'cover',
              borderRadius: 42, border: '4px solid rgba(130,185,255,0.85)',
              boxShadow: '0 0 60px rgba(40,120,220,0.35)',
            }}
          />
        )}
        {scene.formula && <SlopeDiagram />}
        <div style={{position: 'absolute', top: 150, width: '100%', textAlign: 'center',
          color: '#5fd0ff', fontSize: 30, letterSpacing: 8, fontWeight: 700}}>
          {scene.kicker?.toUpperCase()}
        </div>
        <div style={{position: 'absolute', top: 200, width: '100%', textAlign: 'center',
          color: 'white', fontSize: 62, fontWeight: 800, lineHeight: '80px', whiteSpace: 'pre-line'}}>
          {scene.title}
        </div>
        {(scene.body || scene.sub) && (
          <div style={{position: 'absolute', top: 1290, width: '100%', textAlign: 'center',
            color: '#dbe6ff', fontSize: 40, lineHeight: '56px', whiteSpace: 'pre-line',
            paddingLeft: 60, paddingRight: 60}}>
            {scene.body ?? scene.sub}
          </div>
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const Video: React.FC = () => {
  const frame = useCurrentFrame();
  const t = frame / FPS;
  const active = scenes.reduce((acc, s, i) => (t >= s.t ? i : acc), 0);
  return (
    <AbsoluteFill style={BG}>
      <Audio src="assets/voiceover.mp3" />
      {scenes.map((s, i) => {
        const from = Math.round(s.t * FPS) - (i > 0 ? 15 : 0);
        const dur = Math.round(s.dur * FPS) + (i > 0 ? 15 : 0) + (i < scenes.length - 1 ? 15 : 0);
        const local = frame - from;
        const opacity = interpolate(local, [0, 14, dur - 14, dur], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
        return (
          <Sequence key={s.id} from={from} durationInFrames={dur} style={{opacity}}>
            <SceneView scene={s} />
          </Sequence>
        );
      })}
      {/* progress dots + bar + watermark */}
      <AbsoluteFill style={{pointerEvents: 'none'}}>
        <div style={{position: 'absolute', bottom: 95, width: '100%', display: 'flex', justifyContent: 'center', gap: 46}}>
          {scenes.map((_, i) => (
            <div key={i} style={{width: i === active ? 22 : 16, height: i === active ? 22 : 16, borderRadius: 999,
              background: i <= active ? '#5fd0ff' : 'rgba(70,85,120,0.9)'}} />
          ))}
        </div>
        <div style={{position: 'absolute', bottom: 52, left: 80, right: 80, height: 8, borderRadius: 8, background: 'rgba(40,55,90,0.9)'}}>
          <div style={{width: `${(frame / (30 * FPS)) * 100}%`, height: '100%', borderRadius: 8, background: '#5fd0ff'}} />
        </div>
        <div style={{position: 'absolute', bottom: 150, width: '100%', textAlign: 'center', color: '#5fd0ff', fontSize: 34, fontWeight: 800}}>RGK</div>
        <div style={{position: 'absolute', bottom: 112, width: '100%', textAlign: 'center', color: '#788cb4', fontSize: 24}}>оптический нивелир · обучающее видео</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
