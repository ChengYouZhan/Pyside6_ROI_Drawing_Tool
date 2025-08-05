# ROI-Drawing-APP
Based on PyQT6; Drawing a ROI on frame.

![](data\ROI_TOOL_DEMO.gif)

## How to Use:

   ### Source Code Execution, Environment Setup Required:

   - Python Environment:

     - opencv-python>=4.12.0.88
     - pyside6>=6.9.1

## Software Usage Process:

## 📘 **Usage Instructions**

- Click the **`Drawing Mode`** button to switch drawing modes.  
- Click and drag your mouse to start drawing.  
- Click on a shape to select an existing shape.  
- The selected shape will be highlighted in **🟩 green**.

---

## ⌨️ **Keyboard Shortcuts**

| Key            | Action                                           |
|----------------|--------------------------------------------------|
| **Q**          | Cycle through overlapping shapes                 |
| **Delete**     | Delete the selected shape                        |
| **Ctrl + Z**   | Undo the last action                             |
| **Ctrl + Y**   | Redo the previously undone action                |
| **Esc**        | Stop/cancel current drawing operation            |

---

## 🔺 **Polygon Drawing Mode**

- **Double-click** to finish polygon drawing  
- **Backspace** while drawing a polygon to remove the last point