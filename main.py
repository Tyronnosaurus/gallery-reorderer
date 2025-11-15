import sys
import os
import re
import zipfile
import io
from PIL import Image
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QPushButton, QFileDialog, QGraphicsView, QGraphicsScene, QMessageBox
from PySide6.QtGui import QPen
from PySide6.QtCore import Qt, QPointF
from DraggablePixmapItem import DraggablePixmapItem
from constants import *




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

        # Graphics Scene and View for the thumbnails grid
        self.scene = QGraphicsScene() # Canvas where we draw items like lines and pixmaps
        self.view = QGraphicsView() # Widget where the scene is displayed
        layout.addWidget(self.view)
        self.view.setScene(self.scene)

        self.image_items = [] # List of DraggablePixmapItem instances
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

        # Prepare list of images
        supported_exts = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
        image_paths = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(supported_exts)]
        self.image_items: list[DraggablePixmapItem]  = [DraggablePixmapItem(path,self) for path in image_paths]
        
        # Display in grid
        x, y = PADDING, PADDING # Starting pixel position - top left

        for i, item in enumerate(self.image_items):
            self.scene.addItem(item)
            item.setPos(x, y)

            # Update position for next item
            x += GRID_SIZE
            if (i + 1) % COLS == 0: # Jump to next row if needed
                x = PADDING
                y += GRID_SIZE

        # Enable buttons now that a gallery is loaded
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
        """Get the numerical index of the item based on its position in the grid"""
        col = int(round(pos.x() / GRID_SIZE))
        row = int(round(pos.y() / GRID_SIZE))
        return row * COLS + col
    
    def _refresh_grid(self):
        """Reposition all items to correct grid coordinates"""
        x, y = PADDING, PADDING # Starting pixel position - top left
        
        for i, item in enumerate(self.image_items):
            item.setPos(x, y)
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
        """Create a ZIP archive of the reordered images, removing metadata from each image."""
        if not self.image_dir or not self.image_items:
            return

        # Suggest a default filename based on the folder name
        folder_name = os.path.basename(os.path.normpath(self.image_dir))
        default_filename = os.path.join(self.image_dir, f"{folder_name}.zip")

        # Open save dialog with pre-filled filename
        zip_path, _ = QFileDialog.getSaveFileName(self, "Save ZIP Archive", default_filename, "ZIP Files (*.zip)")

        if not zip_path:
            return

        # Ensure the file has a .zip extension
        if not zip_path.lower().endswith(".zip"):
            zip_path += ".zip"

        sorted_items = self.get_sorted_items()

        try:
            with zipfile.ZipFile(zip_path, 'w') as zipf:
                for item in sorted_items:
                    arcname = os.path.relpath(item.path, self.image_dir)

                    if not REMOVE_METADATA:
                        zipf.write(item.path, arcname) # Write image as is inside the zip (same format & metadata). TODO: Convert to jpg
                        continue
                    else:
                        try:
                            # Open image, strip metadata in memory (not on the original file), write to zip
                            with Image.open(item.path) as img:
                                # Convert image mode to RGB (JPEG doesn't support alpha/transparency)
                                if img.mode in ("RGBA", "LA"):
                                    background = Image.new("RGB", img.size, (255, 255, 255))
                                    background.paste(img, mask=img.split()[-1])  # use alpha channel as mask
                                    img = background
                                else:
                                    img = img.convert("RGB")

                                # Strip metadata by recreating and saving as JPEG
                                data = io.BytesIO()
                                img.save(data, format="JPEG", quality=95, optimize=True)
                                data.seek(0) # Rewind to start for next image

                                # Replace extension in archive name to .jpg
                                arcname = os.path.relpath(item.path, self.image_dir)
                                arcname = os.path.splitext(arcname)[0] + ".jpg"

                                zipf.writestr(arcname, data.getvalue())
                                img.close()

                        except Exception as img_err:
                            zipf.close()  # Close the zip before deleting
                            if os.path.exists(zip_path):
                                os.remove(zip_path)
                            QMessageBox.critical(
                                self,
                                "Error",
                                f"Failed to process '{os.path.basename(item.path)}':\n{img_err}\n\nThe unfinished ZIP archive has been deleted.",
                                QMessageBox.StandardButton.Ok
                            )
                            return  # Abort the entire operation

            QMessageBox.information(self, "Done", f"ZIP archive created at:\n{zip_path}", QMessageBox.StandardButton.Ok)
        except Exception as e:
            if os.path.exists(zip_path):
                os.remove(zip_path)
            QMessageBox.critical(
                self,
                "Error",
                f"Failed to create ZIP archive:\n{e}\n\nThe unfinished ZIP file has been deleted.",
                QMessageBox.StandardButton.Ok
            )




if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ImageReorderApp()
    window.show()
    sys.exit(app.exec())
