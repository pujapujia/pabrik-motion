import React from 'react';
import {Composition} from 'remotion';
import {GAYA} from './gaya/daftar';

const contoh = {fps: 30, durasi: 3, kata: [], adegan: [{tipe: 'angka', mulai: 0, selesai: 3, nilai: 60, akhiran: ' dtk', keterangan: 'contoh'}], sfx: []};
export const Root: React.FC = () => (
  <>
    {Object.entries(GAYA).map(([id, Komp]) => (
      <Composition key={id} id={id} component={Komp} fps={30} width={1080} height={1920} durationInFrames={90} defaultProps={contoh as any}
        calculateMetadata={({props}) => ({durationInFrames: Math.round((props as any).durasi * ((props as any).fps || 30))})} />
    ))}
  </>
);
