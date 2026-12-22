# -*- coding: utf-8 -*-
"""Canli dongu her ceyregin basinda calisir (15 dakikada bir). KIBAR=1 ise o ilk 4 dakikada veri istegi atma, sirayi ona birak."""
import os, sys, time
from datetime import datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tunel_v3 as T

if os.environ.get("KIBAR"):
    _get, _ara = T.api_get, float(os.environ.get("KIBAR_ARA", "0"))

    def _kibar(yol, params):
        while datetime.now().minute % 15 < 4:
            time.sleep(5)
        if _ara:
            time.sleep(_ara)
        return _get(yol, params)
    T.api_get = _kibar
