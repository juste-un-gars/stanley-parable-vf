"""Mesure la hauteur médiane (F0, en Hz) des parties voisées d'un ou plusieurs .wav."""
import sys, numpy as np, librosa

def f0_median(path):
    y, sr = librosa.load(path, sr=16000)
    f0, voiced, _ = librosa.pyin(y, fmin=50, fmax=300, sr=sr, frame_length=1024)
    f0 = f0[voiced & ~np.isnan(f0)]
    return float(np.median(f0)) if len(f0) else float("nan")

if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(f"{f0_median(p):6.1f} Hz  {p}")
