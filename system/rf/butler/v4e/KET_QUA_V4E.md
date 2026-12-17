# Butler 8x8 FR4 - v4e (sim, HFSS 2018.2, ghep 3 mien con luoi min + SMA)
Dải 3.7-3.9 GHz, FR4 er 4.4 tan 0.02 h 1.6. Tat ca la MO PHONG.

| Ban | IL max (dB) | Lech bien do (dB) | Sai pha (do) | S11 (dB) | Cach ly (dB) |
|---|---|---|---|---|---|
| v2c (cu) | 3.88 | 4.33 | 17.2 | -15.7 | -19.3 |
| v4c tran | 3.42 | 1.31 | 6.2 | -15.5 | -18.6 |
| v4d tran | 3.39 | 1.01 | 8.2 | -17.5 | -18.9 |
| **v4e tran** | **3.40** | **0.90** | **3.8** | **-17.3** | **-18.9** |
| **v4e + 16 SMA** | **3.55** | **1.06** | **5.7** | **-14.3** | **-19.3** |

Spec: IL<=3.5, lech<=1, pha<=8, S11/cach ly <= -15.
Con thieu (co SMA): IL 3.55 (vuot 0.05 dB), lech 1.06 (vuot 0.06 dB), S11 -14.3 (chua toi -15). Cach ly -19 dat.
Luu y: 2 mien con (c4e_top/bot) bao "Adaptive Passes did not converge"; chua chay goc dung sai (er/h) cho v4e.
File: fullwave/exports/Butler_FW_v4e_stitch_ordered.s16p; geom: fullwave/geom_v4e.json, geom_v4e_sma.json (fab), layout fullwave/layout_v4/v4e*.png; script opt_v4/post_d.py, queue_f.ps1.

## SLL (xem SLL_v4e.md, sll_v4e.csv)
Butler v4e (co SMA) x far-field nhung 2x8 A4, taper B (-1.9 dB cot 1,2,7,8), 3.7-3.9 GHz, xau nhat 2 pol:
B1/B8 -15.4/-15.0, B4/B5 -14.3/-13.7, B3/B6 -11.7/-12.1 (hut ~1 dB so voi -13), B2/B7 -8.2/-8.1 (spec -8). Bien do deu: 2-3 dB xau hon.
Gain taper B 10.1-16.8 dBi (da gom IL Butler). 4.0 GHz chua co far-field. Chua co goc dung sai er/h cho v4e.
## Noi dung goi
metrics.json, band.png, af_8beam.png (co SMA), *_bare (board tran), butler_v4e_{bare,withSMA}.s16p, layout/ (dxf, gerber, png, netlist), SLL_v4e.md, sll_v4e.csv/json/py.
