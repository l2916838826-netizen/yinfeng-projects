from engine import *
for name,*args in EXAMPLES:
    try:
        a=analyze(*args)
        print(name, a['status'],a['guards'],a['latex'],[c['name'] for c in a['cards']])
    except Exception as error:
        import traceback
        traceback.print_exc()

