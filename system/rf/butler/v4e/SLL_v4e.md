# SLL 8 beam, Butler v4e + mang 2x8 A4 (sim)

Nguon: S-param Butler v4e (full-wave, co 16 SMA) x far-field nhung 2x8 A4 (HFSS, 3.6-3.9 GHz; 4.0 GHz chua co far-field). Gom IL Butler + pad taper B (-1.9 dB cot 1,2,7,8). Cat phi=0. SLL xau nhat cua 2 pol. Chua gom lech tan so/cap/dau noi. `ideal` = Butler ly tuong khong IL (de thay phan do sai so Butler).

Spec SLL: <= -13 dB (+-7.6, +-23, +-41 deg), <= -8 dB (+-67 deg).

| Beam | theta dinh (deg) | SLL deu 3.7-3.9 (dB) | SLL taper B 3.6 / 3.7 / 3.8 / 3.9 (dB) | taper B xau nhat 3.7-3.9 | Gain taper B (dBi) | Ideal Butler taper B |
|---|---|---|---|---|---|---|
| B1 | +7 | -12.6 | -16.1 / -16.2 / -16.0 / -15.4 | -15.4 | 16.5..16.8 | -15.6 |
| B2 | -57 | -6.0 | -6.5 / -8.2 / -8.8 / -9.6 | -8.2 | 10.4..11.7 | -7.6 |
| B3 | +39 | -9.6 | -13.3 / -12.7 / -12.2 / -11.7 | -11.7 | 13.8..14.7 | -12.2 |
| B4 | -22 | -11.6 | -14.4 / -14.5 / -14.3 / -14.4 | -14.3 | 16.0..16.2 | -14.5 |
| B5 | +22 | -11.2 | -14.0 / -13.9 / -13.7 / -13.8 | -13.7 | 16.2..16.5 | -14.0 |
| B6 | -39 | -9.7 | -13.8 / -13.0 / -12.5 / -12.1 | -12.1 | 14.2..15.0 | -12.6 |
| B7 | +57 | -6.0 | -6.2 / -8.1 / -8.7 / -9.4 | -8.1 | 10.1..11.6 | -7.4 |
| B8 | -7 | -12.4 | -16.0 / -15.8 / -15.5 / -15.0 | -15.0 | 16.6..16.8 | -15.9 |

Nhan xet:
- Taper B cai thien 2-4 dB so voi bien do deu. Dat spec: B1, B8 (-15.0..-15.4), B4, B5 (-13.7..-14.3), B2, B7 (~-8.1, vua du -8).
- Chua dat: B3, B6 (+-39 deg): -11.7..-12.1 so voi -13 (hut ~1 dB). Ideal Butler (khong sai so) cung chi -12.2..-12.6, nen day gioi han cua taper B + pattern phan tu, khong phai loi Butler v4e.
- So voi Butler ly tuong, Butler v4e lam SLL xau hon 0.2-0.9 dB o B1, B3-B6, B8 (B2, B7 tot hon 0.6-0.7 dB); gain thap hon ideal ~3.3 dB (IL Butler + SMA + pad -1.9 dB).
- Dinh beam +-67 deg thuc te nam o +-57..58 deg do pattern phan tu roll-off.