import sys
import os
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QPushButton, QFileDialog,
    QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QMessageBox, QGraphicsItem
)
from PySide6.QtGui import QPen
from PySide6.QtCore import Qt, QPointF
from windows_thumbs import get_thumbnail_qpixmap
import subprocess
import re

GRID_SIZE = 260
THUMB_SIZE = 250
COLS = 5

PADDING = (GRID_SIZE - THUMB_SIZE)/2 # Padding inside each grid cell


class DraggablePixmapItem(QGraphicsPixmapItem):
    """A QGraphicsPixmapItem that can be dragged and dropped within a grid."""
    def __init__(self, path, parent_app):
        
        # Load the Windows thumbnail instead of full image for performance
        thumb = get_thumbnail_qpixmap(path, THUMB_SIZE)
        super().__init__(thumb)

        # Alternatively if not using Windows, load full image (slower):
        #super().__init__(QPixmap(path).scaled(THUMB_SIZE, THUMB_SIZE, Qt.AspectRatioMode.KeepAspectRatio))

        self.path = path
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
        snapped_x = round(new_pos.x() / GRID_SIZE) * GRID_SIZE
        snapped_y = round(new_pos.y() / GRID_SIZE) * GRID_SIZE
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


class ImageReorderApp(QWidget):

    def __init__(self):
        """Initialize the main application window."""
        super().__init__()
        self.setWindowTitle("Image Reorder Tool")
        self.resize(900, 700)

        layout = QVBoxLayout(self)

        self.open_button = QPushButton("Open Folder")
        self.shuffle_button = QPushButton("Shuffle Items")
        self.apply_button = QPushButton("Apply order (set number prefixes)")
        self.zip_button = QPushButton("Create ZIP Archive")
        self.shuffle_button.setEnabled(False)
        self.apply_button.setEnabled(False)
        self.zip_button.setEnabled(False)

        layout.addWidget(self.open_button)
        layout.addWidget(self.shuffle_button)
        layout.addWidget(self.apply_button)
        layout.addWidget(self.zip_button)

        # Graphics View and Scene for the thumbnails grid
        self.view = QGraphicsView()
        layout.addWidget(self.view)

        self.scene = QGraphicsScene()
        self.view.setScene(self.scene)

        self.image_items = []
        self.image_dir = None

        self.open_button.clicked.connect(self.open_folder)
        self.shuffle_button.clicked.connect(self.shuffle_items)
        self.apply_button.clicked.connect(self.apply_order)
        self.zip_button.clicked.connect(self.create_zip_archive)

        self._draw_grid()


    def _draw_grid(self):
        """Draw light grid lines for snapping visualization"""
        pen = QPen(Qt.GlobalColor.lightGray)
        pen.setWidth(1)
        width = 2000
        height = 2000
        for x in range(0, width, GRID_SIZE):
            self.scene.addLine(x, 0, x, height, pen)
        for y in range(0, height, GRID_SIZE):
            self.scene.addLine(0, y, width, y, pen)    


    def open_folder(self):
        """Open a folder and load images into the grid."""
        folder = QFileDialog.getExistingDirectory(self, "Select Image Folder")
        if not folder:
            return

        self.image_dir = folder
        self._draw_grid()
        self.image_items.clear()

        # Load images
        supported_exts = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
        images = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(supported_exts)]

        # Display in grid
        x, y = PADDING, PADDING # Starting pixel position - top left

        for i, path in enumerate(images):
            item = DraggablePixmapItem(path,self)
            self.scene.addItem(item)
            item.setPos(x, y)
            self.image_items.append(item)

            # Update position for next item
            x += GRID_SIZE
            if (i + 1) % COLS == 0: # Jump to next row if needed
                x = PADDING
                y += GRID_SIZE

        self.apply_button.setEnabled(True)
        self.shuffle_button.setEnabled(True)
        self.zip_button.setEnabled(True)

    def get_sorted_items(self):
        """ Returns list of images' paths in the order they have in the grid. Sorts by Y, then X position visually."""
        return sorted(self.image_items, key=lambda i: (i.pos().y(), i.pos().x()))

    def reorder_items(self, moved_item, old_pos, new_pos):
        """Shift items when one is moved to a new position."""
        old_index = self._pos_to_index(old_pos)
        new_index = self._pos_to_index(new_pos)

        if old_index == new_index:
            self._refresh_grid()
            return

        # Reorder list
        self.image_items.pop(old_index)
        self.image_items.insert(new_index, moved_item)

        # Refresh grid layout
        self._refresh_grid()

    def _pos_to_index(self, pos: QPointF):
        """Convert grid coordinate to list index"""
        col = int(round(pos.x() / GRID_SIZE))
        row = int(round(pos.y() / GRID_SIZE))
        return row * COLS + col
    
    def _refresh_grid(self):
        """Reposition all items to correct grid coordinates"""
        x, y = PADDING, PADDING
        for i, item in enumerate(self.image_items):
            item.setPos(QPointF(x, y))
            x += GRID_SIZE
            if (i + 1) % COLS == 0:
                x = PADDING
                y += GRID_SIZE


    def shuffle_items(self):
        """Randomly shuffle items in the grid."""
        import random
        random.shuffle(self.image_items)
        self._refresh_grid()


    def apply_order(self):
        """Rename files on disk to reflect current order in grid."""
        if not self.image_dir or not self.image_items:
            return

        sorted_items = self.get_sorted_items()
        for index, item in enumerate(sorted_items, start=1):
            old_path = item.path
            folder, old_name = os.path.split(old_path)

            new_name = self.add_index_to_filename(old_name, index)
            new_path = os.path.join(folder, new_name)

            # Avoid overwriting by renaming to temp first if needed
            if new_path != old_path:
                os.rename(old_path, new_path)
                item.path = new_path

        QMessageBox.information(self, "Done", "Images renamed successfully!", QMessageBox.StandardButton.Ok)


    def add_index_to_filename(self, old_name, index, padding=3):
        """Helper to add/modify index prefix in filename. If existing prefix is 8 digits, does not modify it since it is the date."""
        
        prefix = f"{index:0{padding}d}_"    # e.g. "025_"

        match = re.match(r'^(\d+)_', old_name)
        if match:
            # There's already a numerical prefix "xxxx_"
            digits = match.group(1)
            
            if len(digits) == 8:
                # Numerical prefix is the date -> Keep the old prefix and prepend a new one
                return prefix + old_name
            else:
                # Otherwise, replace the existing prefix
                return re.sub(r'^\d+_', prefix, old_name)
        else:
            # No prefix → just add one
            return prefix + old_name



    def create_zip_archive(self):
        pass

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ImageReorderApp()
    window.show()
    sys.exit(app.exec())
