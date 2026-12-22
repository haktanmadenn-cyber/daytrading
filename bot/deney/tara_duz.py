# -*- coding: utf-8 -*-
"""Uzun tam tarama, hisse bolunmesine gore duzeltilmis. Kullanim: tam_uzun.py ile ayni."""
import duz
duz.kur()
import tam_uzun as TU
if __name__ == "__main__":
    TU.main()
    print("bolunmeler", duz.BOLUNME)
