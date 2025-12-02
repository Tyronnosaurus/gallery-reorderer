from PySide6.QtWidgets import QGraphicsView, QGraphicsScene, QMessageBox
from PySide6.QtGui import QPen
from PySide6.QtCore import Qt, QPointF
from DraggablePixmapItem import DraggablePixmapItem
from constants import *
from typing import cast, List
import send2trash # pip install send2trash


class ThumbnailGridView(QGraphicsView):
    """ A QGraphicsView with a grid background for snapping thumbnails."""

    def __init__(self, parent=None):
        super().__init__(parent)
        
        # Create and attach scene
        self._scene = QGraphicsScene()
        self.setScene(self._scene)

        self.image_items: list[DraggablePixmapItem]  = [] # List of DraggablePixmapItem instances
        
        self._draw_gridlines()
        

    def _draw_gridlines(self):
        """Draw light grid lines for snapping visualization"""
        pen = QPen(Qt.GlobalColor.lightGray)
        pen.setWidth(LINE_WIDTH)
        width = GRID_SIZE * COLS
        height = GRID_SIZE * 10  # * ((len(self.image_items) + COLS - 1) // COLS) + 1

        for x in range(0, width+LINE_WIDTH, GRID_SIZE):
            self._scene.addLine(x, 0, x, height, pen)
        for y in range(0, height+LINE_WIDTH, GRID_SIZE):
            self._scene.addLine(0, y, width, y, pen)  


    def draw_grid(self):
        """Place all items in the grid according to their order in self.image_items"""
        # Add items to scene
        for i, item in enumerate(self.image_items):
            self._scene.addItem(item)
            
        # Position them
        self._refresh_grid() 
            


    def _refresh_grid(self):
        """Reposition all items to correct grid coordinates"""
        x, y = PADDING, PADDING # Starting pixel position - top left
        
        for i, item in enumerate(self.image_items):
            item.setPos(x, y)
            x += GRID_SIZE
            if (i + 1) % COLS == 0:
                x = PADDING
                y += GRID_SIZE


    def get_sorted_items(self):
        """ Returns list of images' paths in the order they have in the grid. Sorts by Y, then X position visually."""
        return sorted(self.image_items, key=lambda i: (i.pos().y(), i.pos().x()))


    def reorder_items(self, moved_item, old_pos, new_pos):
        """Shift items when one is moved to a new position."""
        old_index = self._pos_to_index(old_pos)
        new_index = self._pos_to_index(new_pos)

        if old_index == new_index:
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
    

    def shuffle_items(self):
        """Randomly shuffle items in the grid."""
        import random
        random.shuffle(self.image_items)
        self._refresh_grid()


    def clear_items(self):
        """Remove all items from the grid."""
        for item in self.image_items:
            self._scene.removeItem(item)
        self.image_items.clear()


    def keyPressEvent(self, event):
        """Capture key presses such as Delete."""
        if event.key() == Qt.Key.Key_Delete:
            self.delete_item()
            return

        # Otherwise, pass the event upward
        super().keyPressEvent(event)


    def delete_item(self):
        """Delete the currently selected item (and the corresponding file) """
        selected_items = self._scene.selectedItems()
        if not selected_items:
            return  # Nothing selected

        # Cast to correct type (not necessary, but helps intellisense give better suggestions)
        selected_items = cast(List[DraggablePixmapItem], self._scene.selectedItems())
        
        ## Delete selected items
        # Ask for confirmation if deleting multiple files, just in case
        if (len(selected_items)>1):
            reply = QMessageBox.question(self, "Confirm Deletion", f"Send {len(selected_items)} images to Trash?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.No:
                return
            
        files_to_delete = [x.path.replace('/','\\') for x in selected_items]
        del_success = self.delete_files(files_to_delete)
        
        ## Delete from scene
        for item in selected_items:
            self._scene.removeItem(item)

        ## Remove from main list
        if del_success:
            # Get indices of each item, based on their positions in the grid
            indices = [self._pos_to_index(x.pos()) for x in selected_items]

            # Remove images from main list (do it in an aux copy to reduce shifting)
            filtered = [item for idx, item in enumerate(self.image_items) if idx not in indices]
            self.image_items = filtered

            # Refresh grid layout
            self._refresh_grid()



    def delete_files(self, files):
        if not files:   # Empty list
            return
        try:
            send2trash.send2trash(files)
            return True
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to send to trash:\n{e}")
        return False