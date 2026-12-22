"""Local smoke test for the window, its worker and result widgets."""
from pathlib import Path
import traceback
def verify(app):
    root=app.root
    def check():
        if app.job is not None:
            root.after(120,check)
            return
        try:
            assert app.shown,app.heading.cget('text')
            assert len(app.images)>=1
            if 'x + 1' in app.current[0]:
                if not app.detail:
                    app.reveal()
                    root.after(350,check)
                    return
                if '--capture' in __import__('sys').argv: screenshot(root)
                app.load(app.examples[1][1:])
                app.run()
                root.after(150,check)
                return
            if app.current[0].startswith('x²'):
                card=app.shown['cards'][0]
                assert card['next']
                app.advance(card['next'])
                root.after(150,check)
                return
            assert '2, 3' in app.shown['status'],app.shown
            Path('ui-check.txt').write_text('OK '+app.shown['status'],encoding='utf8')
        except Exception:
            Path('ui-check.txt').write_text(traceback.format_exc(),encoding='utf8')
        app.close()
    if app.job is not None:
        root.after(100,verify,app)
        return
    app.load(app.examples[0][1:])
    app.run()
    check()

def screenshot(root):
    from PIL import Image
    import ctypes as c
    D=c.windll
    U=D.user32
    G=D.gdi32
    hwnd=U.GetParent(root.winfo_id())
    w,h=root.winfo_width(),root.winfo_height()
    src=U.GetDC(hwnd)
    dst=G.CreateCompatibleDC(src)
    bmp=G.CreateCompatibleBitmap(src,w,h)
    before=G.SelectObject(dst,bmp)
    U.PrintWindow(hwnd,dst,3)
    buf=c.create_string_buffer(w*h*4)
    G.GetBitmapBits(bmp,w*h*4,buf)
    im=Image.frombuffer('RGB',(w,h),buf.raw,'raw','BGRX',0,1)
    im.save('preview.png')
    G.SelectObject(dst,before)
    G.DeleteObject(bmp)
    G.DeleteDC(dst)
    U.ReleaseDC(hwnd,src)

