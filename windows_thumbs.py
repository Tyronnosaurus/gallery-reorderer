from ctypes import POINTER, byref, cast, windll, c_void_p, c_wchar_p
from ctypes.wintypes import SIZE, UINT, HANDLE, HBITMAP
from comtypes import GUID, IUnknown, COMMETHOD, HRESULT
from PIL import Image
import win32ui  # pip install pywin32
from PySide6.QtGui import QPixmap
from PIL.ImageQt import ImageQt


shell32 = windll.shell32
shell32.SHCreateItemFromParsingName.argtypes = [c_wchar_p, c_void_p, POINTER(GUID), POINTER(HANDLE)]
shell32.SHCreateItemFromParsingName.restype = HRESULT

SIIGBF_RESIZETOFIT = 0

class IShellItemImageFactory(IUnknown):
    _case_insensitive_ = True
    _iid_ = GUID('{bcc18b79-ba16-442f-80c4-8a59c30c463b}')
    _idlflags_ = []

IShellItemImageFactory._methods_ = [
    COMMETHOD([], HRESULT, 'GetImage',
        ( ['in'], SIZE, 'size' ),
        ( ['in'], UINT, 'flags' ),
        ( ['out'], POINTER(HBITMAP), 'phbm' )),
    ]

LP_IShellItemImageFactory = POINTER(IShellItemImageFactory)

def get_thumbnail_image(filename, icon_size):
    ''' Returns thumbnail image as PIL image '''
    h_siif = HANDLE()
    filename = filename.replace('/', '\\') # Next line requires Windows-style paths with '\
    hr = shell32.SHCreateItemFromParsingName(filename, 0, byref(IShellItemImageFactory._iid_), byref(h_siif))

    if hr < 0:
        raise Exception(f'SHCreateItemFromParsingName failed: {hr}')
    
    h_siif = cast(h_siif, LP_IShellItemImageFactory)
    h_bitmap = h_siif.GetImage(SIZE(icon_size, icon_size), SIIGBF_RESIZETOFIT) # type: ignore[attr-defined]
    
    py_bitmap = win32ui.CreateBitmapFromHandle(h_bitmap)  # type: ignore[attr-defined]
    info = py_bitmap.GetInfo()
    data = py_bitmap.GetBitmapBits(True)
    handle_ptr = c_void_p(h_bitmap)
    windll.gdi32.DeleteObject(handle_ptr)


    return Image.frombuffer('RGB', (info['bmWidth'], info['bmHeight']), data, 'raw', 'BGRX', 0, 1).copy()


def get_thumbnail_qpixmap(filename, icon_size):
    ''' Returns thumbnail image as QPixmap '''
    pil_img = get_thumbnail_image(filename, icon_size)  
    qim = ImageQt(pil_img)
    return QPixmap.fromImage(qim)



if __name__ == "__main__":
    # Simple test to display a thumbnail in a PySide6 window
    import sys
    from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget
    THUMB_SIZE = 600
    app = QApplication(sys.argv)
    
    pixmap = get_thumbnail_qpixmap(r"D:\path\image.png", THUMB_SIZE)
    
    window = QWidget()
    window.setWindowTitle("File Thumbnail Viewer")
    layout = QVBoxLayout()

    label = QLabel()
    label.setPixmap(pixmap)
    label.setScaledContents(True)
    label.setFixedSize(THUMB_SIZE, THUMB_SIZE)

    layout.addWidget(label)
    window.setLayout(layout)
    window.show()
    sys.exit(app.exec_())

