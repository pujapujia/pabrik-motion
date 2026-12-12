// Gaya "Arsip Sinematik": foto/arsip asli + peta + grafis spidol, kamera 3D (2.5D parallax).
// Setiap jenis adegan menerima data dari rencana (JSON) — tidak ada isi yang ditulis mati.
import React from 'react';
import {AbsoluteFill, Img, useCurrentFrame, spring, Easing, interpolate} from 'remotion';
import {C, E, EIO, KUNING, MERAH, lerp, Sinema, Pita, Coret, elips, Masuk, LatarBlur, Meja} from '../../umum/dasar';

export type Label = {atas: string; bawah?: string};
export type Gambar = {src: string; w: number; h: number; fg?: string; bg?: string; blur?: string};
export type Adegan = {
  tipe: string; mulai: number; selesai: number; label?: Label; gerak?: string; suasana?: string; guncang?: number;
  gambar?: Gambar; kutipan?: string;
  nilai?: number; awalan?: string; akhiran?: string; keterangan?: string; bagian?: number; total?: number; label_bagian?: string; label_sisa?: string;
  peta?: {src: string; w: number; h: number; titik: {x: number; y: number; nama: string; utama?: boolean}[]; rute?: number[][]; fokus?: number[]};
  kiri?: Gambar & {label: string}; kanan?: Gambar & {label: string};
  titik_waktu?: {tahun: string; teks: string}[];
  teks_besar?: string;
};
type P = {a: Adegan; dur: number; idx: number};

const FILTER_SUASANA: Record<string, string> = {
  malam: 'brightness(0.62) contrast(1.25) saturate(0.6) hue-rotate(185deg) sepia(0.15)',
  tegang: 'contrast(1.25) saturate(0.85) brightness(0.85)',
  hangat: 'sepia(0.35) saturate(1.2) brightness(1.02)',
  normal: 'contrast(1.06)',
};

// ---------------- foto 2.5D ----------------
const GERAK: Record<string, {rotY: number[]; rotX: number[]; geser: number[]; zoom: number[]}> = {
  dorong: {rotY: [-6, 4], rotX: [5, 2], geser: [0, 0], zoom: [1.0, 1.18]},
  kiri: {rotY: [-16, 8], rotX: [6, 2], geser: [110, -110], zoom: [1.02, 1.1]},
  kanan: {rotY: [14, -8], rotX: [4, 6], geser: [-110, 110], zoom: [1.02, 1.12]},
  orbit: {rotY: [-22, 18], rotX: [8, 3], geser: [60, -60], zoom: [1.06, 1.06]},
  mundur: {rotY: [6, -4], rotX: [2, 6], geser: [0, 0], zoom: [1.22, 1.0]},
};
export const Foto: React.FC<P> = ({a, dur, idx}) => {
  const fr = useCurrentFrame();
  const g = a.gambar!;
  const gk = GERAK[a.gerak ?? ''] ?? Object.values(GERAK)[idx % 5];
  const t = lerp(fr, [0, dur], [0, 1], Easing.inOut(Easing.sin));
  const L = (x: number[]) => x[0] + (x[1] - x[0]) * t;
  const potret = g.h > g.w * 1.05;
  const lebar = potret ? 900 : Math.min(1340, 1340 * Math.max(1, (g.w / g.h) / 1.5));
  const tinggi = (lebar * g.h) / g.w;
  const top = Math.max(200, 820 - tinggi / 2); const left = 540 - lebar / 2;
  const goyang = a.guncang != null && fr > a.guncang * 30 ? Math.sin((fr - a.guncang * 30) * 1.9) * lerp(fr - a.guncang * 30, [0, 20], [14, 0], Easing.out(Easing.quad)) : 0;
  const filter = FILTER_SUASANA[a.suasana ?? 'normal'] ?? FILTER_SUASANA.normal;
  const punyaLapis = !!(g.fg && g.bg);
  return (
    <Masuk dur={dur} arah={idx % 2 ? 1 : -1}>
      <LatarBlur g={g} tint={a.suasana === 'malam' ? 'rgba(2,10,28,0.72)' : 'rgba(4,8,16,0.4)'} />
      <AbsoluteFill style={{perspective: 1400, perspectiveOrigin: '540px 900px', transform: `translate(${goyang}px, ${goyang * 0.4}px)`}}>
        <AbsoluteFill style={{transformStyle: 'preserve-3d', transformOrigin: `540px ${top + tinggi / 2}px`, filter,
          transform: `translateX(${L(gk.geser)}px) scale(${L(gk.zoom)}) rotateX(${L(gk.rotX)}deg) rotateY(${L(gk.rotY)}deg)`}}>
          {punyaLapis ? (
            <>
              <Img src={g.bg!} style={{position: 'absolute', left: left - lebar * 0.06, top: top - tinggi * 0.06, width: lebar * 1.12, height: tinggi * 1.12, transform: 'translateZ(-220px)'}} />
              <Img src={g.fg!} style={{position: 'absolute', left, top, width: lebar, height: tinggi, transform: 'translateZ(60px)', filter: 'drop-shadow(0 30px 40px rgba(0,0,0,0.45))'}} />
            </>
          ) : (
            <Img src={g.src} style={{position: 'absolute', left, top, width: lebar, height: tinggi, boxShadow: '0 40px 80px rgba(0,0,0,0.6)'}} />
          )}
        </AbsoluteFill>
      </AbsoluteFill>
      {a.guncang != null && <AbsoluteFill style={{background: MERAH, opacity: lerp(fr - a.guncang * 30, [0, 2, 20], [0, 0.22, 0], Easing.out(Easing.quad))}} />}
      <Sinema gelap={a.suasana === 'malam' ? 0.85 : 0.72} />
      {a.label && <Pita x={idx % 2 ? 100 : 160} y={230} atas={a.label.atas} bawah={a.label.bawah} mulai={10} rot={idx % 2 ? -2.5 : 2} />}
    </Masuk>
  );
};

// ---------------- peta 3D ----------------
export const Peta: React.FC<P> = ({a, dur, idx}) => {
  const fr = useCurrentFrame();
  const pt = a.peta!; const PW = pt.w, PH = pt.h;
  const rute = pt.rute && pt.rute.length > 1 ? pt.rute : null;
  const panjang = rute ? rute.slice(1).reduce((s, p, i) => s + Math.hypot(p[0] - rute[i][0], p[1] - rute[i][1]), 0) : 0;
  const t = lerp(fr, [10, dur - 12], [0, 1], Easing.inOut(Easing.quad));
  const titikPada = (u: number) => {
    if (!rute) return pt.fokus ?? [PW / 2, PH / 2];
    const Lt = panjang * u; let acc = 0;
    for (let i = 1; i < rute.length; i++) {
      const d = Math.hypot(rute[i][0] - rute[i - 1][0], rute[i][1] - rute[i - 1][1]);
      if (acc + d >= Lt) { const k = (Lt - acc) / (d || 1); return [rute[i - 1][0] + (rute[i][0] - rute[i - 1][0]) * k, rute[i - 1][1] + (rute[i][1] - rute[i - 1][1]) * k]; }
      acc += d;
    }
    return rute[rute.length - 1];
  };
  const pos = titikPada(t);
  const fokus = rute ? pos : (pt.fokus ?? [PW / 2, PH / 2]);
  const z0 = Math.min(1080 / PW, 1300 / PH);
  const z = rute ? lerp(fr, [0, dur], [z0 * 2.2, z0 * 1.05]) : lerp(fr, [0, dur], [z0 * 1.0, z0 * 2.6]);
  const tilt = lerp(fr, [0, dur], idx % 2 ? [42, 30] : [28, 44]);
  const rot = lerp(fr, [0, dur], idx % 2 ? [-6, 0] : [3, -4]);
  const pulse = (fr % 24) / 24;
  const s = 1 / z;
  // label kota yang berdekatan digeser ke bawah-kiri supaya tidak saling tumpuk
  const dekat = (i: number) => pt.titik.slice(0, i).some((q) => Math.hypot(q.x - pt.titik[i].x, q.y - pt.titik[i].y) < 170 * s);
  return (
    <Masuk dur={dur}>
      <AbsoluteFill style={{perspective: 1500, perspectiveOrigin: '540px 820px', background: '#060f1c'}}>
        <div style={{position: 'absolute', left: 540, top: 900, width: PW, height: PH, transformOrigin: '0 0',
          transform: `rotateX(${tilt}deg) rotateZ(${rot}deg) scale(${z}) translate(${-fokus[0]}px, ${-fokus[1]}px)`}}>
          <div style={{position: 'absolute', left: -PW, top: -PH, width: PW * 3, height: PH * 3, background: '#060f1c'}} />
          <Img src={pt.src} style={{position: 'absolute', left: 0, top: 0, width: PW, height: PH}} />
          <div style={{position: 'absolute', inset: 0, background: 'linear-gradient(180deg, #060f1c 0%, rgba(6,15,28,0) 12%, rgba(6,15,28,0) 88%, #060f1c 100%)'}} />
          <div style={{position: 'absolute', inset: 0, background: 'linear-gradient(90deg, #060f1c 0%, rgba(6,15,28,0) 8%, rgba(6,15,28,0) 94%, #060f1c 100%)'}} />
          <svg width={PW} height={PH} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
            {rute && <path d={'M ' + rute.map((p) => `${p[0]} ${p[1]}`).join(' L ')} fill="none" stroke={KUNING} strokeWidth={10 * s} strokeLinecap="round"
              strokeDasharray={panjang} strokeDashoffset={panjang * (1 - t)} style={{filter: `drop-shadow(0 0 ${12 * s}px rgba(255,210,63,0.8))`}} />}
            {pt.titik.map((p, i) => {
              const m = 6 + i * 10; const k = spring({frame: fr - m, fps: 30, config: {damping: 12}});
              if (fr < m) return null;
              return (
                <g key={i} transform={`translate(${p.x} ${p.y}) scale(${s})`}>
                  {p.utama && <circle r={30 + pulse * 90} fill="none" stroke={MERAH} strokeWidth={6} opacity={1 - pulse} />}
                  <circle r={(p.utama ? 22 : 15) * k} fill={p.utama ? MERAH : 'white'} stroke={p.utama ? 'white' : '#0b1a2a'} strokeWidth={5} />
                  <text x={dekat(i) ? -30 : 30} y={dekat(i) ? 62 : 14} textAnchor={dekat(i) ? 'end' : 'start'} fontFamily="Inter" fontWeight={700} fontSize={44} fill="white" opacity={k}
                    style={{paintOrder: 'stroke', stroke: 'rgba(3,10,20,0.9)', strokeWidth: 10}}>{p.nama}</text>
                </g>
              );
            })}
            {rute && <g transform={`translate(${pos[0]} ${pos[1]}) scale(${s})`}><circle r={34} fill="rgba(255,210,63,0.25)" /><circle r={14} fill={KUNING} stroke="#111" strokeWidth={4} /></g>}
          </svg>
        </div>
      </AbsoluteFill>
      <Sinema gelap={0.6} />
      {a.label && <Pita x={90} y={240} atas={a.label.atas} bawah={a.label.bawah} mulai={6} rot={2} />}
    </Masuk>
  );
};

// ---------------- dokumen / lukisan / koran di atas meja ----------------
export const Dokumen: React.FC<P> = ({a, dur, idx}) => {
  const fr = useCurrentFrame();
  const g = a.gambar!;
  const t = lerp(fr, [0, dur], [0, 1], Easing.inOut(Easing.sin));
  const potret = g.h > g.w;
  const W = potret ? 760 : 1000; const H = (W * g.h) / g.w;
  const L0 = 540 - W / 2; const T0 = Math.max(330, 860 - H / 2);
  const kanan = idx % 2 === 0;
  return (
    <Masuk dur={dur} arah={kanan ? 1 : -1}>
      <Meja />
      <AbsoluteFill style={{perspective: 1300, perspectiveOrigin: '540px 820px'}}>
        <AbsoluteFill style={{transformStyle: 'preserve-3d', transformOrigin: '540px 860px',
          transform: `translateY(${-60 * t}px) scale(${1.0 + 0.18 * t}) rotateX(${20 - 12 * t}deg) rotateZ(${(kanan ? -4 : 3) + (kanan ? 3 : -3) * t}deg)`}}>
          <div style={{position: 'absolute', left: L0 - 18, top: T0 - 18, width: W + 36, height: H + 36, background: '#ebe1c8', boxShadow: '0 40px 60px rgba(0,0,0,0.6), 0 10px 20px rgba(0,0,0,0.4)'}} />
          <Img src={g.src} style={{position: 'absolute', left: L0, top: T0, width: W, height: H}} />
          <svg width={1080} height={1920} style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
            <Coret d={elips(540, T0 + H * 0.5, W * 0.38, H * 0.18, -3)} mulai={Math.round(dur * 0.35)} dur={16} panjang={2400} />
          </svg>
        </AbsoluteFill>
      </AbsoluteFill>
      <Sinema gelap={0.7} />
      {a.label && <Pita x={100} y={230} atas={a.label.atas} bawah={a.label.bawah} mulai={6} rot={-1.5} />}
      {a.kutipan && <Pita x={110} y={Math.min(1240, T0 + H + 70)} atas={`"${a.kutipan}"`} mulai={Math.round(dur * 0.45)} rot={1.5} size={40} />}
    </Masuk>
  );
};

// ---------------- angka besar (+ grid titik bagian/total) ----------------
export const Angka: React.FC<P> = ({a, dur}) => {
  const fr = useCurrentFrame();
  const fmt = (n: number) => Math.round(n).toLocaleString('id-ID');
  const grid = a.bagian != null && a.total != null && a.total > 0;
  const nilai = lerp(fr, [6, Math.min(50, dur - 10)], [0, a.nilai ?? a.bagian ?? 0], E);
  let isiGrid: React.ReactNode = null;
  if (grid) {
    const total = a.total!, bagian = a.bagian!;
    const per = total > 2400 ? Math.ceil(total / 2400) : 1;
    const n = Math.ceil(total / per), nb = Math.round(bagian / per);
    const kol = n > 1200 ? 46 : n > 400 ? 30 : n > 100 ? 16 : 10;
    const jarak = Math.min(18.5 * 46 / kol, 60); const r = jarak * 0.34;
    const gx = 540 - (kol * jarak) / 2, gy = 520;
    const muncul = lerp(fr, [6, 36], [0, n], Easing.out(Easing.quad));
    const isi = lerp(fr, [40, Math.min(85, dur - 8)], [0, nb], EIO);
    const dots: React.ReactNode[] = [];
    for (let i = 0; i < n && i <= muncul; i++) {
      const c = i % kol, rr = Math.floor(i / kol);
      dots.push(<circle key={i} cx={gx + c * jarak + jarak / 2} cy={gy + rr * jarak + jarak / 2} r={r}
        fill={i < isi ? KUNING : fr > 85 ? 'rgba(255,90,80,0.85)' : 'rgba(255,255,255,0.7)'} />);
    }
    const rows = Math.ceil(n / kol);
    isiGrid = (
      <>
        <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>{dots}</svg>
        <div style={{position: 'absolute', left: gx, top: gy + rows * jarak + 16, display: 'flex', gap: 28, fontFamily: 'Inter', fontWeight: 700, fontSize: 30, color: 'white', opacity: lerp(fr, [55, 70], [0, 1])}}>
          <span><span style={{color: KUNING}}>●</span> {a.label_bagian ?? ''}</span><span><span style={{color: '#ff5a50'}}>●</span> {a.label_sisa ?? ''}</span>
          {per > 1 && <span style={{opacity: 0.7}}>(1 titik = {per})</span>}
        </div>
      </>
    );
  }
  const tampil = grid ? lerp(fr, [40, Math.min(85, dur - 8)], [0, a.bagian!], EIO) : nilai;
  return (
    <Masuk dur={dur}>
      {a.gambar ? <LatarBlur g={a.gambar} gelap={0.72} /> : <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 35%, #16243d, #04070d 75%)'}} />}
      {isiGrid}
      <div style={{position: 'absolute', left: 0, right: 0, top: grid ? 200 : 560, textAlign: 'center'}}>
        <div style={{fontFamily: 'Mont', fontWeight: 800, fontSize: grid ? 120 : 210, color: KUNING, lineHeight: 1, textShadow: '0 6px 30px rgba(0,0,0,0.9)'}}>
          {a.awalan ?? ''}{fmt(tampil)}{grid ? <span style={{color: 'white', fontSize: 64}}> / {fmt(a.total!)}</span> : <span style={{fontSize: 90}}>{a.akhiran ?? ''}</span>}
        </div>
        {a.keterangan && <div style={{fontFamily: 'Inter', fontWeight: 700, fontSize: 40, color: 'white', letterSpacing: 3, marginTop: 14, padding: '0 60px', textTransform: 'uppercase', opacity: 0.92}}>{a.keterangan}</div>}
      </div>
      <Sinema gelap={0.5} />
    </Masuk>
  );
};

// ---------------- potret tokoh keluar dari bingkai ----------------
export const Potret: React.FC<P> = ({a, dur}) => {
  const fr = useCurrentFrame();
  const g = a.gambar!;
  const t = lerp(fr, [0, dur], [0, 1], Easing.inOut(Easing.sin));
  const pop = spring({frame: fr - 10, fps: 30, config: {damping: 14, stiffness: 120}});
  const potret = g.h > g.w;
  const W = potret ? 600 : 720; const H = (W * g.h) / g.w; const L = 540 - W / 2; const T = Math.max(300, 800 - H / 2);
  return (
    <Masuk dur={dur}>
      <Meja />
      <AbsoluteFill style={{perspective: 1200, perspectiveOrigin: '540px 760px'}}>
        <AbsoluteFill style={{transformStyle: 'preserve-3d', transformOrigin: '540px 780px', transform: `rotateY(${-16 + 26 * t}deg) rotateX(${10 - 6 * t}deg) scale(${1 + 0.12 * t})`}}>
          <div style={{position: 'absolute', left: L - 26, top: T - 26, width: W + 52, height: H + 110, background: '#f3ecdc', transform: 'rotate(-3deg)', boxShadow: '0 40px 70px rgba(0,0,0,0.6)'}} />
          <div style={{position: 'absolute', left: L, top: T, width: W, height: H, overflow: 'hidden', transform: 'rotate(-3deg)'}}>
            <Img src={g.src} style={{width: W, height: H, filter: g.fg ? 'brightness(0.8)' : undefined}} />
          </div>
          {g.fg && <Img src={g.fg} style={{position: 'absolute', left: L - 40, top: T - 60, width: W + 80, height: H + 60,
            transform: `rotate(-3deg) translateZ(${130 * pop}px) translateY(${-40 * pop}px) scale(${1 + 0.08 * pop})`,
            filter: 'drop-shadow(0 30px 30px rgba(0,0,0,0.55))', clipPath: 'inset(0 0 9% 0)'}} />}
        </AbsoluteFill>
      </AbsoluteFill>
      <Sinema gelap={0.7} />
      {a.label && <Pita x={120} y={Math.min(1230, T + H + 120)} atas={a.label.atas} bawah={a.label.bawah} mulai={18} rot={-2} />}
    </Masuk>
  );
};

// ---------------- perbandingan dua foto ----------------
export const Perbandingan: React.FC<P> = ({a, dur}) => {
  const fr = useCurrentFrame();
  const kartu = (g: Gambar & {label: string}, kiri: boolean) => {
    const p = spring({frame: fr - (kiri ? 4 : 14), fps: 30, config: {damping: 13}});
    const W = 470; const H = Math.min(700, (W * g.h) / g.w);
    return (
      <div style={{position: 'absolute', left: kiri ? 50 : 560, top: 520, width: W, transform: `translateY(${(1 - p) * 300}px) rotate(${kiri ? -3 : 3}deg)`, opacity: Math.min(1, p * 2)}}>
        <div style={{background: '#f3ecdc', padding: 16, paddingBottom: 70, boxShadow: '0 30px 60px rgba(0,0,0,0.6)'}}>
          <Img src={g.src} style={{width: W - 32, height: H - 32, objectFit: 'cover'}} />
          <div style={{fontFamily: 'Ketik', fontSize: 38, color: '#1b1b1b', marginTop: 14, textAlign: 'center'}}>{g.label}</div>
        </div>
      </div>
    );
  };
  const vs = spring({frame: fr - 24, fps: 30, config: {damping: 9}});
  return (
    <Masuk dur={dur}>
      <Meja />
      {a.kiri && kartu(a.kiri, true)}
      {a.kanan && kartu(a.kanan, false)}
      <div style={{position: 'absolute', left: 480, top: 820, width: 120, height: 120, borderRadius: 60, background: MERAH, color: 'white', fontFamily: 'Mont', fontWeight: 800,
        fontSize: 54, display: 'flex', alignItems: 'center', justifyContent: 'center', transform: `scale(${vs})`, boxShadow: '0 10px 30px rgba(0,0,0,0.5)'}}>VS</div>
      <Sinema gelap={0.65} />
      {a.label && <Pita x={110} y={240} atas={a.label.atas} bawah={a.label.bawah} mulai={6} rot={-1.5} />}
    </Masuk>
  );
};

// ---------------- garis waktu ----------------
export const Timeline: React.FC<P> = ({a, dur}) => {
  const fr = useCurrentFrame();
  const tt = a.titik_waktu ?? [];
  const n = Math.max(1, tt.length);
  const top = 420, bawah = 1300; const step = (bawah - top) / Math.max(1, n - 1);
  const garis = lerp(fr, [6, Math.min(dur - 10, 20 + n * 14)], [0, 1], E);
  return (
    <Masuk dur={dur}>
      {a.gambar ? <LatarBlur g={a.gambar} gelap={0.75} /> : <Meja />}
      <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
        <line x1={200} y1={top} x2={200} y2={top + (bawah - top) * garis} stroke={KUNING} strokeWidth={8} strokeLinecap="round" />
      </svg>
      {tt.map((x, i) => {
        const m = 10 + i * 14; const p = spring({frame: fr - m, fps: 30, config: {damping: 12}});
        const y = n === 1 ? (top + bawah) / 2 : top + i * step;
        return (
          <div key={i} style={{position: 'absolute', left: 170, top: y - 30, display: 'flex', alignItems: 'center', gap: 34, opacity: Math.min(1, p * 2), transform: `translateX(${(1 - p) * 60}px)`}}>
            <div style={{width: 60, height: 60, borderRadius: 30, background: KUNING, border: '6px solid #111'}} />
            <div>
              <div style={{fontFamily: 'Mont', fontWeight: 800, fontSize: 64, color: 'white', lineHeight: 1, textShadow: '0 4px 20px rgba(0,0,0,0.8)'}}>{x.tahun}</div>
              <div style={{fontFamily: 'Ketik', fontSize: 36, color: '#f1e6cc', maxWidth: 700, marginTop: 6}}>{x.teks}</div>
            </div>
          </div>
        );
      })}
      <Sinema gelap={0.6} />
      {a.label && <Pita x={110} y={230} atas={a.label.atas} bawah={a.label.bawah} mulai={4} rot={-1.5} />}
    </Masuk>
  );
};

// ---------------- penutup ----------------
export const Penutup: React.FC<P> = ({a, dur}) => {
  const fr = useCurrentFrame();
  const z = lerp(fr, [0, dur], [1.2, 1.0], Easing.out(Easing.cubic));
  const tb = spring({frame: fr - 12, fps: 30, config: {damping: 14}});
  return (
    <Masuk dur={dur}>
      {a.gambar ? (
        <AbsoluteFill style={{transform: `scale(${z})`}}>
          <LatarBlur g={a.gambar} gelap={0.55} />
          <Img src={a.gambar.fg ?? a.gambar.src} style={{position: 'absolute', left: 90, top: 520, width: 900, height: (900 * a.gambar.h) / a.gambar.w, objectFit: 'contain',
            filter: 'brightness(0.75) drop-shadow(0 30px 40px rgba(0,0,0,0.6))'}} />
        </AbsoluteFill>
      ) : <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 40%, #142238, #02050a 75%)'}} />}
      {a.teks_besar && <div style={{position: 'absolute', left: 60, right: 60, top: 260, textAlign: 'center', fontFamily: 'Mont', fontWeight: 800, fontSize: 92,
        color: 'white', lineHeight: 1.05, transform: `scale(${0.8 + 0.2 * tb})`, opacity: interpolate(tb, [0, 0.5], [0, 1], C), textShadow: '0 6px 40px rgba(0,0,0,0.9)'}}>{a.teks_besar}</div>}
      <Sinema gelap={0.8} />
      {a.label && <Pita x={330} y={a.teks_besar ? 560 : 280} atas={a.label.atas} bawah={a.label.bawah} mulai={8} rot={-2} />}
    </Masuk>
  );
};

export const JENIS: Record<string, React.FC<P>> = {
  foto: Foto, peta: Peta, dokumen: Dokumen, angka: Angka, potret: Potret, perbandingan: Perbandingan, timeline: Timeline, penutup: Penutup,
};
