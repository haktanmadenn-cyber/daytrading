# -*- coding: utf-8 -*-
"""AYRIM (salt okunur arastirma): karda kalan ayarlari zarara dusenlerden ne ayiriyor, ve
"son donemde test et, en iyisini sonraki donemde oyna" yontemi ise yariyor mu?
Yeni islem uretmez; uzun taramanin gun gun sonuclarini okur. Panele, listelere, botlara dokunmaz.

Cikti (hisse basina):
  c_SYM.npz : yeterince islem yapan her ayarin CEYREK CEYREK ozeti (kar, islem gunu, kazanan gun, +100 $ ustu gun, en iyi 3 gun)
  y_SYM.npz : yuruyen secim sinavi (her 5 gunde bir: son L gunun en iyi 30 ayari -> sonraki H gunde ne yapti)
  g_SYM.npz : dort kesim tarihinde secilen en iyi 30 ayarin gunluk serisi
Olcu: her isleme 100 $ prim, maliyetler dusulmus. bull = her gun, bear = sadece ayi gunleri (MA 30/20/3).
Kullanim: python bot/deney/ayrim_veri.py HAM_KLASOR DUZ_KLASOR YON_KLASOR GUNLUK_KLASOR CIKTI"""
import os, sys, json, glob, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from multiprocessing import Pool
import numpy as np
import pandas as pd
from uzun_ma_opt import durum as ma_durum

KESIM = ["2024-12-31", "2025-06-30", "2025-12-31", "2026-06-30"]
EN_AZ = (60, 30)                       # 716 gunde en az islem gunu (bull, bear); kesimlerde oransal
GERI = [10, 21, 42, 63, 126, 252, 0]   # geriye bakis (is gunu); 0 = bastan beri
ENAZ_G = [3, 4, 6, 8, 12, 21, 0]       # o pencerede en az islem gunu; 0 = oransal 60
ILERI = [5, 10, 21, 63]
BAS, ADIM, K = 252, 5, 30


def bul(sym, *kl):
    for k in kl:
        f = glob.glob(os.path.join(k, "**", f"{sym}_uzun.npz"), recursive=True)
        if f:
            return f[0]


def piyasa(c):
    """dunku kapanista bilinen piyasa hali: 0-3 (oynaklik dusuk/yuksek x yonsuz/yonlu), kendi son 1 yilina gore."""
    r = np.log(c).diff(); v = r.rolling(20).std(); er = (c - c.shift(20)).abs() / c.diff().abs().rolling(20).sum()
    s = (v > v.rolling(252, min_periods=100).median()).astype(int) * 2 + (er > er.rolling(252, min_periods=100).median()).astype(int)
    return s.shift(1).fillna(0).astype(int)


def ust(S, k):
    k = min(k, len(S)); i = np.argpartition(-S, k - 1)[:k]
    return i[np.argsort(-S[i], kind="stable")]


def sembol(a):
    f, fyon, gunluk, cikti, tum = a
    sym = os.path.basename(f).split("_")[0]; t0 = time.time(); z = np.load(f); gl = [str(x) for x in z["gunler"]]; R = z["R"]; NS, NF, G = R.shape
    dj = json.load(open(os.path.join(gunluk, f"{sym}.json"))); g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
    st = pd.Series(ma_durum(g.c.values, 30, 20, 3), index=g.index).reindex(gl).fillna(2).astype(int).values
    ph = piyasa(g.c.astype(float)).reindex(tum).ffill().fillna(0).astype(int).values
    cq = np.array([(int(x[:4]) - 2024) * 4 + (int(x[5:7]) - 1) // 3 for x in gl]); NC = 12
    M = z["M"]; kol = [str(x) for x in z["kol"]]; ek = np.stack([M[:, :, kol.index(x)] for x in ("n", "kaz", "hold", "giris", "prim")], -1)
    RL = None
    if fyon:
        zy = np.load(fyon)
        if "RL" in zy.files and [str(x) for x in zy["gunler"]] == gl:
            RL = zy["RL"]
    ix = {d: i for i, d in enumerate(tum)}; yer = np.array([ix[d] for d in gl]); T = len(tum)
    say = np.array([sum(x <= k for x in gl) for k in KESIM] + [G])
    adim = np.arange(BAS, T - 5 + 1, ADIM); NG = len(GERI) + 1
    out, yur, gun = {}, {}, {}
    for ti in (0, 1):
        m = np.ones(G, bool) if ti == 0 else st == 1
        P, N, W, B, BS, T3, PL, IX = [], [], [], [], [], [], [], []
        kn, kp = [], []
        SK = np.full((2, NG, len(adim), NF * K), -np.inf, np.float32); SI = np.zeros((2, NG, len(adim), NF * K), np.int32); SO = np.zeros((2, NG, len(adim), NF * K, len(ILERI)), np.float32); SN = np.zeros((2, NG, len(adim), NF * K), np.float32)
        TO = np.zeros((NG, len(adim), len(ILERI))); TI = np.zeros((NG, len(adim))); TK = np.zeros((NG, len(adim), len(ILERI))); TNG = np.zeros((NG, len(adim), len(ILERI)))
        for fi in range(NF):
            r = R[:, fi, :].astype(np.float32) * 100; r[:, ~m] = 0; nz = r != 0
            cn = np.cumsum(nz, 1); cp = np.cumsum(r, 1, dtype=np.float64)
            nk = np.stack([cn[:, s - 1] if s > 0 else np.zeros(NS, int) for s in say], 1); pk = np.stack([cp[:, s - 1] if s > 0 else np.zeros(NS) for s in say], 1)
            kn.append(nk); kp.append(pk)
            tut = np.flatnonzero((nk >= np.maximum(10, EN_AZ[ti] * say / 716.0)[None, :]).any(1))
            rt = r[tut]
            p = np.zeros((len(tut), NC), np.float32); n = np.zeros((len(tut), NC), np.uint8); w = n.copy(); b = n.copy(); bs = p.copy(); t3 = np.zeros((len(tut), NC, 3), np.float32); pl = p.copy()
            for q in range(NC):
                s = np.flatnonzero(cq == q)
                if not len(s):
                    continue
                x = rt[:, s]; p[:, q] = x.sum(1); n[:, q] = (x != 0).sum(1); w[:, q] = (x > 0).sum(1); b[:, q] = (x >= 100).sum(1); bs[:, q] = np.where(x >= 100, x, 0).sum(1)
                t3[:, q] = -np.sort(np.partition(-x, 2, 1)[:, :3], 1) if x.shape[1] >= 3 else 0
                if RL is not None:
                    y = RL[tut, fi][:, s].astype(np.float32) * 100; y[:, ~m[s]] = 0; pl[:, q] = y.sum(1)
            P.append(p); N.append(n); W.append(w); B.append(b); BS.append(bs); T3.append(t3); PL.append(pl); IX.append(tut.astype(np.int32) * NF + fi)
            # ---- yuruyen secim ----
            F = np.zeros((T + 1, NS), np.float32); F[yer + 1] = r.T; Z = F != 0
            C = np.cumsum(F, 0, dtype=np.float64).astype(np.float32); C2 = np.cumsum(F * F, 0, dtype=np.float64).astype(np.float32); CN = np.cumsum(Z, 0).astype(np.float32)
            # C[t] = ilk t gunun toplami; t. gun = tum[t] oynanacak ilk gun
            hal = {}
            for h in range(4):
                mh = np.r_[False, ph == h]; hal[h] = tuple(np.cumsum(np.where(mh[:, None], q, 0), 0, dtype=np.float64).astype(np.float32) for q in (F, F * F, Z))
            for ai, t in enumerate(adim):
                ileri = np.stack([C[min(t + H, T)] - C[t] for H in ILERI], 1); ng = np.stack([CN[min(t + H, T)] - CN[t] for H in ILERI], 1)
                for li in range(NG):
                    if li < len(GERI):
                        L = GERI[li]; b0 = t - L if L else 0; S, SS, Nn = C[t] - C[b0], C2[t] - C2[b0], CN[t] - CN[b0]; ea = ENAZ_G[li] or 60 * t / 716.0
                    else:                                   # benzer piyasa hali: gecmiste bugunku hale benzeyen gunler
                        a_, b_, c_ = hal[int(ph[t])]; S, SS, Nn = a_[t], b_[t], c_[t]; ea = 12
                    ok = np.flatnonzero(Nn >= ea)
                    if not len(ok):
                        continue
                    TO[li, ai] += ileri[ok].sum(0); TI[li, ai] += len(ok); TK[li, ai] += (ileri[ok] > 0).sum(0); TNG[li, ai] += ng[ok].sum(0)
                    for mi in (0, 1):
                        sk = S[ok] if mi == 0 else S[ok] / np.sqrt(np.maximum(SS[ok], 1e-6))
                        u = ust(sk, K); o = ok[u]; j = slice(fi * K, fi * K + len(u))
                        SK[mi, li, ai, j] = sk[u]; SI[mi, li, ai, j] = o * NF + fi; SO[mi, li, ai, j] = ileri[o]; SN[mi, li, ai, j] = ng[o, 2]
            del F, Z, C, C2, CN, hal, r, cn, cp
        ad = "ab"[ti]
        q2 = lambda x, d: np.clip(np.round(np.concatenate(x) / d), -32000, 32000).astype(np.int16)
        out.update({ad + "ix": np.concatenate(IX), ad + "P": q2(P, 0.25), ad + "N": np.concatenate(N), ad + "W": np.concatenate(W), ad + "B": np.concatenate(B), ad + "BS": q2(BS, 1), ad + "T3": q2(T3, 1)})
        if RL is not None:
            out[ad + "PL"] = q2(PL, 0.25)
        e = ek.reshape(NS * NF, -1)[out[ad + "ix"]]; out[ad + "ek"] = e.astype(np.float32)
        # yuruyen: filtreler arasi en iyi 30
        sira = np.argsort(-SK, axis=-1, kind="stable")[..., :K]
        yur.update({ad + "sk": np.take_along_axis(SK, sira, -1), ad + "ix": np.take_along_axis(SI, sira, -1), ad + "so": np.take_along_axis(SO, sira[..., None], 3).astype(np.float16), ad + "sn": np.take_along_axis(SN, sira, -1).astype(np.uint8),
                    ad + "to": TO, ad + "ti": TI, ad + "tk": TK, ad + "tn": TNG})
        # secilenlerin gunluk serisi
        kn = np.stack(kn, 1).reshape(NS * NF, -1); kp = np.stack(kp, 1).reshape(NS * NF, -1); GI, GR = [], []
        for ki in range(len(KESIM)):
            for e_ in (60, 30):
                ok = np.flatnonzero(kn[:, ki] >= max(10, e_ * say[ki] / 716.0)); u = ok[ust(kp[ok, ki], K)] if len(ok) else np.zeros(0, int)
                u = np.r_[u, np.full(K - len(u), -1)]; GI.append(u)
                x = np.zeros((K, G), np.float16); v = u >= 0; x[v] = R[u[v] // NF, u[v] % NF, :] * m[None, :]; GR.append(x)
        gun.update({ad + "ix": np.array(GI, np.int32), ad + "r": np.stack(GR)})
    np.savez_compressed(os.path.join(cikti, f"c_{sym}.npz"), say=say, **out)
    np.savez_compressed(os.path.join(cikti, f"y_{sym}.npz"), adim=adim, hal=ph, **yur)
    np.savez_compressed(os.path.join(cikti, f"g_{sym}.npz"), gunler=np.array(gl), st=st, **gun)
    print(sym, "gun", G, "ayi gunu", int((st == 1).sum()), "bull", len(out["aix"]), "bear", len(out["bix"]), "yon", RL is not None, f"{time.time() - t0:.0f} sn", flush=True)
    return sym


def main(ham, duz, yon, gunluk, cikti):
    os.makedirs(cikti, exist_ok=True)
    syms = sorted({os.path.basename(f).split("_")[0] for f in glob.glob(os.path.join(ham, "**", "*_uzun.npz"), recursive=True)})
    D = [bul(s, duz, ham) for s in syms]; tum = sorted({str(x) for f in D for x in np.load(f)["gunler"]})
    duzlu = [s for s in syms if bul(s, duz)]
    print(len(D), "sembol", len(tum), "gun", tum[0], tum[-1], "duzeltilmis:", duzlu, flush=True)
    with Pool(int(os.environ.get("ISCI", "3"))) as p:
        p.map(sembol, [(f, None if s in duzlu else bul(s, yon), gunluk, cikti, tum) for s, f in zip(syms, D)], chunksize=1)
    json.dump({"sembol": syms, "tum": tum, "duz": duzlu, "kesim": KESIM, "geri": GERI, "enaz_g": ENAZ_G, "ileri": ILERI, "bas": BAS, "adim": ADIM}, open(os.path.join(cikti, "bilgi.json"), "w"))


if __name__ == "__main__":
    main(*sys.argv[1:6])
