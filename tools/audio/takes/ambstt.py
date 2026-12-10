import sys
from direct import *
for f in sys.argv[1:]:
    t, w = stt_words(f); print(f.split("/")[-1], repr(t), len(w))
