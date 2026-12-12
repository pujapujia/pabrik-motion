import React from 'react';
import {AbsoluteFill, Audio, Sequence, interpolate, staticFile} from 'remotion';
import {JENIS, Adegan} from './adegan';
import {CaptionSinkron, Kata, C} from '../../umum/dasar';

export type PropsVideo = {
  fps: number; durasi: number; judul?: string;
  narasi?: string; musik?: string; volume_musik?: number;
  kata: Kata[]; adegan: Adegan[]; sfx: {src: string; at: number; vol?: number}[];
};

export const ArsipSinematik: React.FC<PropsVideo> = (p) => {
  const fps = p.fps || 30;
  const total = Math.round(p.durasi * fps);
  return (
    <AbsoluteFill style={{background: '#03060c'}}>
      {p.adegan.map((a, i) => {
        const Komp = JENIS[a.tipe] ?? JENIS.foto;
        const from = Math.round(a.mulai * fps);
        const dur = Math.max(10, Math.round(a.selesai * fps) - from);
        return <Sequence key={i} from={from} durationInFrames={dur}><Komp a={a} dur={dur} idx={i} /></Sequence>;
      })}
      <CaptionSinkron kata={p.kata} />
      {p.narasi && <Audio src={p.narasi} />}
      {p.musik && <Audio src={p.musik} volume={(f) => interpolate(f, [0, 15, total - 45, total], [0, p.volume_musik ?? 0.22, p.volume_musik ?? 0.22, 0], C)} />}
      {p.sfx.map((s, i) => <Sequence key={i} from={Math.max(0, Math.round(s.at * fps))}><Audio src={s.src.startsWith('http') ? s.src : staticFile(s.src)} volume={s.vol ?? 0.5} /></Sequence>)}
    </AbsoluteFill>
  );
};
