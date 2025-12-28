#!/usr/bin/env python3
import sys
import time
import os

# Add the eve_library to the Python path so we can import it
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'eve_library'))

from py_cfeve import cfeve

#===========================================================================
#
# Touch Drawing Test Tool
# 
# This application creates a simple drawing tool to test touch accuracy.
# - White background
# - Red drawing lines
# - Thick lines for visibility
# - Real-time touch feedback
#
#===========================================================================

# EVE module configuration
CFA_MODULE = 'CFAF480128A0-039TC-A1'
CFA_MODULE_INTERFACE = 'rpispi'

class DrawingApp:
    def __init__(self, eve):
        self.eve = eve
        
        # Touch state
        self.touch_active = False
        self.previous_touch_active = False
        self.last_touch_x = 0
        self.last_touch_y = 0
        self.current_touch_x = 0
        self.current_touch_y = 0
        
        # Drawing settings
        self.line_width = 8  # Thick lines for visibility
        self.pen_color = (255, 0, 0)  # Red color
        
        # Store drawing points for persistence
        self.drawing_points = []
        self.current_stroke = []
        
        print(f"Drawing canvas: {self.eve.LCD_WIDTH}x{self.eve.LCD_HEIGHT}")
        print("Touch screen to draw!")
        print("Drawing will persist until you restart the app")
    
    def get_touch_coordinates(self):
        """Read touch coordinates from EVE chip"""
        touch_xy = self.eve.iface.r32(self.eve.defs.EVE_REG_CTOUCH_TOUCH0_XY)
        
        # Extract X and Y coordinates
        touch_x = (touch_xy >> 16) & 0xFFFF
        touch_y = touch_xy & 0xFFFF
        
        # Check if touch is valid (bit 15 set means no touch)
        if (touch_xy & 0x8000) != 0:
            return None, None
        
        return touch_x, touch_y
    
    def handle_touch_events(self):
        """Handle touch events for drawing"""
        touch_x, touch_y = self.get_touch_coordinates()
        
        # Update touch state
        self.previous_touch_active = self.touch_active
        self.touch_active = touch_x is not None and touch_y is not None
        
        if self.touch_active:
            self.current_touch_x = touch_x
            self.current_touch_y = touch_y
        
        if self.touch_active and not self.previous_touch_active:
            # TOUCH START - start new stroke
            self.last_touch_x = touch_x
            self.last_touch_y = touch_y
            self.current_stroke = [(touch_x, touch_y)]
            print(f"Drawing started at: ({touch_x}, {touch_y})")
            
        elif self.touch_active and self.previous_touch_active:
            # TOUCH MOVE - continue stroke
            if touch_x != self.last_touch_x or touch_y != self.last_touch_y:
                # Add point to current stroke
                self.current_stroke.append((touch_x, touch_y))
                self.last_touch_x = touch_x
                self.last_touch_y = touch_y
                
        elif not self.touch_active and self.previous_touch_active:
            # TOUCH END - finish stroke
            if self.current_stroke:
                # Save the completed stroke
                self.drawing_points.append(self.current_stroke.copy())
                print(f"Stroke completed with {len(self.current_stroke)} points")
                self.current_stroke = []
    
    def draw_stroke(self, stroke):
        """Draw a single stroke (list of points)"""
        if len(stroke) < 2:
            # Single point - draw as a circle
            if len(stroke) == 1:
                x, y = stroke[0]
                self.eve.cocmd.point(x << 4, y << 4, self.line_width << 4)
            return
        
        # Draw lines connecting all points in the stroke
        for i in range(len(stroke) - 1):
            x1, y1 = stroke[i]
            x2, y2 = stroke[i + 1]
            self.eve.cocmd.line(x1, y1, x2, y2, self.line_width)
    
    def add_to_display_list(self):
        """Add all drawing elements to the display list"""
        # Set drawing color to red
        self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(*self.pen_color))
        
        # Draw all completed strokes
        for stroke in self.drawing_points:
            self.draw_stroke(stroke)
        
        # Draw current stroke being drawn
        if self.current_stroke:
            self.draw_stroke(self.current_stroke)
        
        # Show touch indicator
        if self.touch_active:
            # Draw a small circle at current touch point
            self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(0, 255, 0))  # Green
            self.eve.cocmd.point(self.current_touch_x << 4, self.current_touch_y << 4, 4 << 4)
        
        # Show status text
        self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(0, 0, 0))  # Black text
        if self.touch_active:
            status_text = f"Drawing at: ({self.current_touch_x}, {self.current_touch_y})"
        else:
            status_text = "Touch screen to draw"
        
        self.eve.cocmd.text(5, 5, 26, 0, status_text)
        
        # Show stroke count
        stroke_count_text = f"Strokes: {len(self.drawing_points)}"
        self.eve.cocmd.text(5, 25, 26, 0, stroke_count_text)

############################################################################

# MAIN PROGRAM

# Read brightness value if specified on command line args
brightness = 50
if len(sys.argv) == 2:
    brightness = int(sys.argv[1])
    if brightness > 100: brightness = 100
    if brightness < 0: brightness = 0

print("brightness: {} pct".format(brightness))
brightness = int((brightness / 100.0) * 128.0)

# Initialize the EVE module and set backlight brightness
eve = cfeve(CFA_MODULE, CFA_MODULE_INTERFACE)
eve.set_backlight(brightness)

# Calibrate if needed
if eve.module.TOUCH_RESISTIVE == True:
    eve.cocmd.manual_calibrate()

# Set up extended touch mode for better touch handling
eve.iface.w8(eve.defs.EVE_REG_CTOUCH_EXTENDED, 0x00)

# Initialize the drawing app
app = DrawingApp(eve)

print("Touch Drawing Test Started")
print("Touch and move your finger to draw")
print("Press Ctrl+C to exit")

loop_count = 0
fps_time = time.perf_counter()

try:
    while True:
        # Handle touch events
        prep_time_start = time.perf_counter()
        app.handle_touch_events()
        prep_time_elapsed = time.perf_counter() - prep_time_start
        
        # Setup display
        setup_time_start = time.perf_counter()
        
        # Start the display list
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CMD_DLSTART)
        
        # Set the clear color to white
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CLEAR_COLOR_RGB(255, 255, 255))
        
        # Clear the screen - this and the previous prevent artifacts between lists
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CLEAR(1, 1, 1))
        
        # Draw the canvas
        app.add_to_display_list()
        
        # Instruct the graphics processor to show the list
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_DISPLAY())
        
        # Make this list active
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CMD_SWAP)
        
        # Flush the cocmd buffer
        eve.buffer_cocmd_flush()
        
        # Update the ring buffer pointer so the graphics processor starts executing
        eve.update_fifo()
        
        setup_time_elapsed = time.perf_counter() - setup_time_start
        
        # Wait until display list is empty before continuing
        wait_time_start = time.perf_counter()
        eve.fifo_wait_until_empty()
        wait_time_elapsed = time.perf_counter() - wait_time_start
        
        # Print timing every 200 loops (less frequent for drawing)
        loop_count += 1
        if loop_count % 200 == 0:
            # Calculate FPS
            fps = 1.0 / ((time.perf_counter() - fps_time) / 200)
            fps_time = time.perf_counter()
            
            print("")
            print("loop-count: {}".format(loop_count))
            print("prep-time: {:.3f}mS".format(prep_time_elapsed * 1000.0))
            print("setup-time: {:.3f}mS".format(setup_time_elapsed * 1000.0))
            print(" wait-time: {:.3f}mS".format(wait_time_elapsed * 1000.0))
            print("       fps: {:.3f}".format(fps))
            print("   strokes: {}".format(len(app.drawing_points)))

except KeyboardInterrupt:
    print("\nExiting Touch Drawing Test...")
    print(f"Final artwork had {len(app.drawing_points)} strokes")
    print("Goodbye!")

############################################################################
