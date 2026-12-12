// Komponen umum yang dipakai semua gaya: font, grain, vignette, caption sinkron, label pita, coretan.
import React from 'react';
import {AbsoluteFill, Img, staticFile, useCurrentFrame, useVideoConfig, interpolate, Easing} from 'remotion';
import {loadFont} from '@remotion/fonts';

loadFont({family: 'Mont', url: staticFile('montserrat-latin-800-normal.woff2'), weight: '800'});
loadFont({family: 'Inter', url: staticFile('inter-latin-700-normal.woff2'), weight: '700'});
loadFont({family: 'Ketik', url: staticFile('special-elite-latin-400-normal.woff2'), weight: '400'});
loadFont({family: 'Spidol', url: staticFile('permanent-marker-latin-400-normal.woff2'), weight: '400'});

export const C = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
export const E = Easing.bezier(0.25, 1, 0.5, 1);
export const EIO = Easing.bezier(0.65, 0, 0.35, 1);
export const lerp = (fr: number, a: number[], b: number[], ease = EIO) => interpolate(fr, a, b, {...C, easing: ease});
export const KUNING = '#FFD23F';
export const MERAH = '#FF3B30';
export const KERTAS = '#F1E6CC';

export const Grain: React.FC<{kuat?: number}> = ({kuat = 0.35}) => {
  const fr = useCurrentFrame();
  const k = Math.floor(fr / 3);
  return <Img src={staticFile('grain.jpg')} style={{position: 'absolute', left: -((k * 37) % 60), top: -((k * 53) % 80), width: 1200, height: 2040,
    opacity: kuat * 0.5, mixBlendMode: 'overlay'}} />;
};

export const Sinema: React.FC<{gelap?: number}> = ({gelap = 0.75}) => (
  <AbsoluteFill style={{pointerEvents: 'none'}}>
    <AbsoluteFill style={{background: `radial-gradient(ellipse 80% 62% at 50% 46%, rgba(0,0,0,0) 45%, rgba(2,4,10,${gelap}) 100%)`}} />
    <AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(2,5,12,0.5) 0%, rgba(0,0,0,0) 16%, rgba(0,0,0,0) 58%, rgba(2,5,12,0.8) 100%)'}} />
    <Grain />
  </AbsoluteFill>
);

// ---------- caption sinkron dengan suara ----------
export type Kata = {t: string; s: number; e: number; a?: boolean};
type Potong = {mulai: number; selesai: number; kata: Kata[]};

export const potongKata = (kata: Kata[], maks = 4): Potong[] => {
  const out: Potong[] = []; let cur: Kata[] = [];
  kata.forEach((k, i) => {
    cur.push(k);
    const next = kata[i + 1];
    const akhirKalimat = /[.!?,;:]$/.test(k.t);
    const jeda = next ? next.s - k.e > 0.35 : true;
    if (cur.length >= maks || akhirKalimat || jeda || !next) {
      out.push({mulai: cur[0].s, selesai: next ? Math.min(next.s, k.e + 0.6) : k.e + 0.8, kata: cur}); cur = [];
    }
  });
  return out;
};

export const CaptionSinkron: React.FC<{kata: Kata[]; y?: number}> = ({kata, y = 1430}) => {
  const fr = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = fr / fps;
  const potong = React.useMemo(() => potongKata(kata), [kata]);
  const p = potong.find((x) => t >= x.mulai - 0.05 && t < x.selesai);
  if (!p) return null;
  return (
    <div style={{position: 'absolute', left: 50, right: 50, top: y, textAlign: 'center', lineHeight: 1.2,
      fontFamily: 'Mont', fontWeight: 800, fontSize: 70, color: 'white', letterSpacing: -0.5}}>
      {p.kata.map((k, i) => {
        const muncul = lerp((t - k.s + 0.06) * fps, [0, 5], [0, 1], E);
        const aktif = t >= k.s && t < k.e + 0.05;
        return (
          <span key={i} style={{display: 'inline-block', margin: '0 0.12em', position: 'relative',
            opacity: muncul, transform: `translateY(${(1 - muncul) * 18}px) scale(${aktif ? 1.06 : 1})`}}>
            {k.a && <span style={{position: 'absolute', left: -8, right: -8, top: '10%', bottom: '2%', background: KUNING, borderRadius: 8,
              transform: `scaleX(${muncul}) rotate(-1.5deg)`, transformOrigin: 'left center'}} />}
            <span style={{position: 'relative', color: k.a ? '#141414' : aktif ? KUNING : 'white',
              textShadow: k.a ? 'none' : '0 3px 14px rgba(0,0,0,0.9), 0 2px 3px rgba(0,0,0,0.95)'}}>{k.t}</span>
          </span>
        );
      })}
    </div>
  );
};

// ---------- label pita kertas (diketik) ----------
export const Pita: React.FC<{x: number; y: number; atas: string; bawah?: string; mulai?: number; rot?: number; size?: number}> =
  ({x, y, atas, bawah, mulai = 0, rot = -3, size = 46}) => {
    const fr = useCurrentFrame();
    const n = Math.floor(interpolate(fr - mulai, [0, atas.length * 1.2], [0, atas.length], C));
    const p = lerp(fr - mulai, [0, 8], [0, 1], E);
    if (fr < mulai || !atas) return null;
    return (
      <div style={{position: 'absolute', left: x, top: y, maxWidth: 1080 - x - 40, transform: `rotate(${rot}deg) scale(${0.85 + 0.15 * p})`, opacity: p,
        background: KERTAS, padding: '14px 26px 12px', boxShadow: '0 10px 30px rgba(0,0,0,0.55)',
        clipPath: 'polygon(1% 4%, 99% 0%, 100% 92%, 97% 100%, 3% 97%, 0% 60%)'}}>
        <div style={{fontFamily: 'Ketik', fontSize: size, color: '#1b1b1b', lineHeight: 1.15}}>{atas.slice(0, n)}<span style={{opacity: n < atas.length ? 1 : 0}}>|</span></div>
        {bawah && <div style={{fontFamily: 'Ketik', fontSize: size * 0.65, color: '#6b2a1a', marginTop: 4, opacity: n >= atas.length ? 1 : 0}}>{bawah}</div>}
      </div>
    );
  };

// ---------- coretan spidol ----------
export const Coret: React.FC<{d: string; mulai: number; dur?: number; warna?: string; tebal?: number; panjang?: number}> =
  ({d, mulai, dur = 14, warna = MERAH, tebal = 9, panjang = 2600}) => {
    const fr = useCurrentFrame();
    const p = lerp(fr - mulai, [0, dur], [0, 1], E);
    return <path d={d} fill="none" stroke={warna} strokeWidth={tebal} strokeLinecap="round" strokeLinejoin="round"
      strokeDasharray={panjang} strokeDashoffset={panjang * (1 - p)} opacity={fr < mulai ? 0 : 0.95}
      style={{filter: 'drop-shadow(0 3px 4px rgba(0,0,0,0.35))'}} />;
  };
export const elips = (cx: number, cy: number, rx: number, ry: number, rot = -4) => {
  const pts: string[] = [];
  for (let i = 0; i <= 44; i++) {
    const a = (i / 40) * Math.PI * 2 - 0.6; const w = 1 + 0.06 * Math.sin(i * 1.7) + (i > 40 ? 0.08 : 0);
    const x = Math.cos(a) * rx * w, y = Math.sin(a) * ry * w; const r = (rot * Math.PI) / 180;
    pts.push(`${(cx + x * Math.cos(r) - y * Math.sin(r)).toFixed(1)} ${(cy + x * Math.sin(r) + y * Math.cos(r)).toFixed(1)}`);
  }
  return 'M ' + pts.join(' L ');
};

// masuk adegan: hentakan zoom (tanpa transparansi — aman untuk lapisan 3D)
export const Masuk: React.FC<{children: React.ReactNode; dur: number; arah?: number}> = ({children, dur, arah = 1}) => {
  const fr = useCurrentFrame();
  const p = lerp(fr, [0, 7], [0, 1], E);
  const out = lerp(fr, [dur - 5, dur], [0, 1], EIO);
  return <AbsoluteFill style={{transform: `scale(${1.14 - 0.14 * p + out * 0.05}) rotate(${(1 - p) * 1.2 * arah}deg)`}}>{children}</AbsoluteFill>;
};

// g.blur = versi buram yang sudah dihitung di Python (cepat). Tanpa itu baru pakai blur CSS (lambat).
export const LatarBlur: React.FC<{g: {src: string; bg?: string; blur?: string}; gelap?: number; tint?: string}> = ({g, gelap = 0.45, tint}) => (
  <AbsoluteFill>
    <Img src={g.blur ?? g.bg ?? g.src} style={{position: 'absolute', left: -700, top: -60, width: 2480, height: 2040, objectFit: 'cover',
      filter: g.blur ? 'saturate(1.1)' : 'blur(28px) saturate(1.1)'}} />
    <AbsoluteFill style={{background: tint ?? `rgba(4,8,16,${gelap})`}} />
  </AbsoluteFill>
);

export const Meja: React.FC = () => <Img src={staticFile('meja.jpg')} style={{position: 'absolute', inset: 0, width: 1080, height: 1920}} />;
