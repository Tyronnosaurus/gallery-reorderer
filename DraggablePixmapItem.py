import os
import subprocess
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsItem
from windows_thumbs import get_thumbnail_qpixmap
from PySide6.QtCore import Qt, QPointF
from constants import *


class DraggablePixmapItem(QGraphicsPixmapItem):
    """A QGraphicsPixmapItem that can be dragged and dropped within a grid."""
    def __init__(self, path, parent_app):
        
        # Load the Windows thumbnail instead of full image for performance
        thumb = get_thumbnail_qpixmap(path, THUMB_SIZE)
        super().__init__(thumb)

        # Alternatively if not using Windows, load full image (slower):
        #super().__init__(QPixmap(path).scaled(THUMB_SIZE, THUMB_SIZE, Qt.AspectRatioMode.KeepAspectRatio))

        self.path = path # Store the path of the image
        self.parent_app = parent_app
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setAcceptDrops(True)
        self.start_pos = None

    def mousePressEvent(self, event):
        """Record start in the grid on press."""
        self.start_pos = self.pos()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        """On release, snap to new grid position and trigger reordering of images that need it."""
        super().mouseReleaseEvent(event)
        new_pos = self.pos()
        snapped_x = round(new_pos.x() / GRID_SIZE) * GRID_SIZE + PADDING
        snapped_y = round(new_pos.y() / GRID_SIZE) * GRID_SIZE + PADDING
        self.setPos(QPointF(snapped_x, snapped_y))
        self.parent_app.reorder_items(self, self.start_pos, QPointF(snapped_x, snapped_y))

    def mouseDoubleClickEvent(self, event):
        """Open the image in the system’s default viewer on double-click."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.open_in_default_app()
        super().mouseDoubleClickEvent(event)

    def open_in_default_app(self):
        """Open image in system default application."""
        try:
            if os.name == 'nt':  # Windows
                os.startfile(self.path)
            elif sys.platform == 'darwin':  # macOS
                subprocess.run(['open', self.path])
            else:  # Linux and others
                subprocess.run(['xdg-open', self.path])
        except Exception as e:
            print(f"Failed to open {self.path}: {e}")
