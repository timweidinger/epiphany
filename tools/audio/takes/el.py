import os, sys, json, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import generate_epiphany_audio as g
KEY = g.get_api_key()
def get(p): return g.api_get(p, key=KEY)
