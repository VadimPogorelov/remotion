import '@fontsource/montserrat/cyrillic-500.css';
import '@fontsource/montserrat/cyrillic-800.css';
import {
  AbsoluteFill,
  Composition,
  Easing,
  interpolate,
  registerRoot,
  useCurrentFrame,
} from 'remotion';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

const Intro: React.FC = () => {
  const frame = useCurrentFrame();
  const appear = (from: number, length: number) =>
    interpolate(frame, [from, from + length], [0, 1], {
      ...clamp,
      easing: Easing.out(Easing.cubic),
    });
  const fade = interpolate(frame, [0, 12, 135, 149], [0, 1, 1, 0], clamp);
  const tagline = appear(36, 20);

  return (
    <AbsoluteFill style={{backgroundColor: '#000'}}>
      <AbsoluteFill
        style={{
          opacity: fade,
          background: 'linear-gradient(135deg, #061030 0%, #0d2260 55%, #143a85 100%)',
          justifyContent: 'center',
          alignItems: 'center',
          fontFamily: 'Montserrat',
          color: 'white',
        }}
      >
        <AbsoluteFill
          style={{
            background: 'radial-gradient(ellipse at 50% 40%, rgba(60,120,230,0.35), transparent 65%)',
            translate: `${interpolate(frame, [0, 149], [-80, 80])}px 0px`,
            scale: '1.15',
          }}
        />
        <div style={{display: 'flex', fontSize: 150, fontWeight: 800, letterSpacing: 12}}>
          {'РУСГЕОКОМ'.split('').map((letter, i) => {
            const p = appear(8 + i * 2, 16);
            return (
              <span key={i} style={{opacity: p, translate: `0px ${(1 - p) * 60}px`}}>
                {letter}
              </span>
            );
          })}
        </div>
        <div
          style={{
            fontSize: 64,
            fontWeight: 500,
            color: '#b9d0ff',
            marginTop: 24,
            opacity: tagline,
            translate: `0px ${(1 - tagline) * 30}px`,
          }}
        >
          — точно и надежно
        </div>
        <div
          style={{
            width: 420 * appear(48, 20),
            height: 5,
            marginTop: 42,
            borderRadius: 3,
            background: 'linear-gradient(90deg, #4f8cff, #d6e4ff)',
          }}
        />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

registerRoot(() => (
  <Composition id="Intro" component={Intro} durationInFrames={150} fps={30} width={1920} height={1080} />
));
