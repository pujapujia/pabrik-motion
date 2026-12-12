// Daftar gaya video. Menambah gaya baru = buat folder di src/gaya/<nama>/ lalu daftarkan di sini
// dan di ../../gaya.json (dipakai dropdown web).
import {ArsipSinematik} from './arsip';
export const GAYA: Record<string, React.FC<any>> = {
  'arsip-sinematik': ArsipSinematik,
};
