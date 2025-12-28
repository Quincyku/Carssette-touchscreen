#!/usr/bin/env python3
import sys
import time
import os

# Add the eve_library to the Python path so we can import it
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'eve_library'))

from py_cfeve import cfeve

#===========================================================================
#
# Icon Dragging Prototype
# 
# This prototype demonstrates touch-based dragging of colored squares
# Features:
# - Two draggable squares (red and blue)
# - Touch detection and drag functionality
# - White background
# - Constrained movement within screen bounds
#
#===========================================================================

# EVE module configuration (same as demo_bounce)
CFA_MODULE = 'CFAF480128A0-039TC-A1'
CFA_MODULE_INTERFACE = 'rpispi'

class DraggableIcon:
    def __init__(self, x, y, size, color_r, color_g, color_b, name):
        self.x = x
        self.y = y
        self.size = size
        self.color_r = color_r
        self.color_g = color_g 
        self.color_b = color_b
        self.name = name
        self.is_being_dragged = False
        self.drag_offset_x = 0
        self.drag_offset_y = 0
    
    def is_touched(self, touch_x, touch_y):
        """Check if touch point is within this icon's bounds"""
        return (touch_x >= self.x and touch_x <= self.x + self.size and
                touch_y >= self.y and touch_y <= self.y + self.size)
    
    def start_drag(self, touch_x, touch_y):
        """Start dragging this icon"""
        self.is_being_dragged = True
        self.drag_offset_x = touch_x - self.x
        self.drag_offset_y = touch_y - self.y
    
    def update_position(self, touch_x, touch_y, screen_width, screen_height):
        """Update icon position during drag, keeping it within screen bounds"""
        if self.is_being_dragged:
            new_x = touch_x - self.drag_offset_x
            new_y = touch_y - self.drag_offset_y
            
            # Constrain to screen bounds (allowing for icon size)
            self.x = max(0, min(new_x, screen_width - self.size))
            self.y = max(0, min(new_y, screen_height - self.size))
            
            # Debug output
            print(f"  Touch at ({touch_x}, {touch_y}), offset ({self.drag_offset_x}, {self.drag_offset_y})")
            print(f"  New pos ({new_x}, {new_y}) -> constrained to ({self.x}, {self.y})")
    
    def stop_drag(self):
        """Stop dragging this icon"""
        self.is_being_dragged = False
    
    def draw(self, eve):
        """Draw this icon to the display"""
        # Set the color
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_COLOR_RGB(self.color_r, self.color_g, self.color_b))
        # Draw filled rectangle
        eve.cocmd.filled_rectangle(self.x, self.y, self.x + self.size, self.y + self.size)

class IconDragDemo:
    def __init__(self, eve):
        self.eve = eve
        self.icons = []
        
        # Create two draggable icons
        icon_size = 80  # Make them larger for easier touch
        margin = 50
        
        # Red square (left side) - fit properly within screen bounds
        red_icon = DraggableIcon(
            10, 10, 100,  # 100x100 icon fits in 128 height
            255, 0, 0, "Red"
        )
        
        # Blue square (right side) 
        blue_icon = DraggableIcon(
            350, 10, 100,  # 100x100 icon fits in 128 height  
            0, 0, 255, "Blue"
        )
        
        print(f"Display size: {self.eve.LCD_WIDTH}x{self.eve.LCD_HEIGHT}")
        print(f"Red icon at: ({red_icon.x}, {red_icon.y}) size: {red_icon.size}")
        print(f"Blue icon at: ({blue_icon.x}, {blue_icon.y}) size: {blue_icon.size}")
        
        self.icons.append(red_icon)
        self.icons.append(blue_icon)
        
        # Touch state tracking
        self.last_touch_x = 0
        self.last_touch_y = 0
        self.touch_active = False
        self.previous_touch_active = False
        self.dragged_icon = None
        self.touch_start_x = 0
        self.touch_start_y = 0
    
    def get_touch_coordinates(self):
        """Read touch coordinates from EVE chip"""
        # Read the touch register
        touch_xy = self.eve.iface.r32(self.eve.defs.EVE_REG_CTOUCH_TOUCH0_XY)
        
        # Extract X and Y coordinates
        touch_x = (touch_xy >> 16) & 0xFFFF
        touch_y = touch_xy & 0xFFFF
        
        # Check if touch is valid (bit 15 set means no touch)
        if (touch_xy & 0x8000) != 0:
            return None, None
        
        return touch_x, touch_y
    
    def handle_touch_events(self):
        """Handle complete touch lifecycle: start, move, end"""
        touch_x, touch_y = self.get_touch_coordinates()
        
        # Update touch state
        self.previous_touch_active = self.touch_active
        self.touch_active = touch_x is not None and touch_y is not None
        
        if self.touch_active and not self.previous_touch_active:
            # TOUCH START - finger just touched the screen
            self.touch_start_x = touch_x
            self.touch_start_y = touch_y
            self.last_touch_x = touch_x
            self.last_touch_y = touch_y
            
            print(f"TOUCH START at: ({touch_x}, {touch_y}) [Screen: {self.eve.LCD_WIDTH}x{self.eve.LCD_HEIGHT}]")
            
            # Check if any icon was touched
            for icon in self.icons:
                if icon.is_touched(touch_x, touch_y):
                    icon.start_drag(touch_x, touch_y)
                    self.dragged_icon = icon
                    print(f"Started dragging {icon.name} icon")
                    break
            
            if self.dragged_icon is None:
                print("Touch started but no icon was hit")
                
        elif self.touch_active and self.previous_touch_active:
            # TOUCH MOVE - finger is moving across the screen
            if touch_x != self.last_touch_x or touch_y != self.last_touch_y:
                print(f"TOUCH MOVE to: ({touch_x}, {touch_y}) [delta: {touch_x - self.last_touch_x}, {touch_y - self.last_touch_y}]")
                
                # Update dragged icon position
                if self.dragged_icon:
                    self.dragged_icon.update_position(touch_x, touch_y, 
                                                    self.eve.LCD_WIDTH, self.eve.LCD_HEIGHT)
                    print(f"Updated {self.dragged_icon.name} icon position to ({self.dragged_icon.x}, {self.dragged_icon.y})")
            
            self.last_touch_x = touch_x
            self.last_touch_y = touch_y
            
        elif not self.touch_active and self.previous_touch_active:
            # TOUCH END - finger lifted off the screen
            print(f"TOUCH END (was at: {self.last_touch_x}, {self.last_touch_y})")
            
            if self.dragged_icon:
                print(f"Stopped dragging {self.dragged_icon.name} icon at ({self.dragged_icon.x}, {self.dragged_icon.y})")
                self.dragged_icon.stop_drag()
                self.dragged_icon = None
    
    def add_to_display_list(self):
        """Add all icons to the display list"""
        for icon in self.icons:
            icon.draw(self.eve)
        
        # Draw position text for debugging
        self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(0, 0, 0))  # Black text
        for i, icon in enumerate(self.icons):
            text = f"{icon.name}: ({icon.x}, {icon.y})"
            self.eve.cocmd.text(10, 10 + (i * 20), 26, 0, text)
        
        # Show touch indicator and state
        if self.touch_active:
            # Draw a green circle at current touch point
            self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(0, 255, 0))
            self.eve.cocmd.point(self.last_touch_x << 4, self.last_touch_y << 4, 8 << 4)
            
            # Show current touch coordinates
            touch_text = f"Touch: ({self.last_touch_x}, {self.last_touch_y})"
            self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(0, 0, 0))
            self.eve.cocmd.text(10, 60, 26, 0, touch_text)
            
            # Show drag state
            if self.dragged_icon:
                drag_text = f"Dragging: {self.dragged_icon.name}"
                self.eve.cocmd.text(10, 80, 26, 0, drag_text)
            else:
                self.eve.cocmd.text(10, 80, 26, 0, "Touch active - no drag")
        else:
            self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(0, 0, 0))
            self.eve.cocmd.text(10, 60, 26, 0, "No touch detected")
            self.eve.cocmd.text(10, 80, 26, 0, "Touch screen to start")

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

# Initialize the demo
demo = IconDragDemo(eve)

print("Icon Dragging Prototype Started")
print("Touch and drag the red and blue squares!")
print("Press Ctrl+C to exit")

loop_count = 0
fps_time = time.perf_counter()

try:
    while True:
        # Handle touch events (prepare phase)
        prep_time_start = time.perf_counter()
        demo.handle_touch_events()
        prep_time_elapsed = time.perf_counter() - prep_time_start
        
        # Setup display
        setup_time_start = time.perf_counter()
        
        # Start the display list
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CMD_DLSTART)
        
        # Set the default clear color to white
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CLEAR_COLOR_RGB(255, 255, 255))
        
        # Clear the screen - this and the previous prevent artifacts between lists
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CLEAR(1, 1, 1))
        
        # Draw all icons
        demo.add_to_display_list()
        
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
        
        # Print timing every 100 loops
        loop_count += 1
        if loop_count % 100 == 0:
            # Calculate FPS
            fps = 1.0 / ((time.perf_counter() - fps_time) / 100)
            fps_time = time.perf_counter()
            
            print("")
            print("loop-count: {}".format(loop_count))
            print("setup-time: {:.3f}mS".format(setup_time_elapsed * 1000.0))
            print(" wait-time: {:.3f}mS".format(wait_time_elapsed * 1000.0))
            print("       fps: {:.3f}".format(fps))

except KeyboardInterrupt:
    print("\nExiting Icon Dragging Prototype...")
    print("Goodbye!")

############################################################################
