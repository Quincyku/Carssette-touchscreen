#!/usr/bin/env python3
import sys
import time
import os

# Add the eve_library to the Python path so we can import it
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'eve_library'))

from py_cfeve import cfeve

#===========================================================================
#
# Touch Calibration Diagnostic Tool
# 
# This tool helps diagnose touch coordinate vs display coordinate issues
# by showing exact touch positions and display references
#
#===========================================================================

# EVE module configuration
CFA_MODULE = 'CFAF480128A0-039TC-A1'
CFA_MODULE_INTERFACE = 'rpispi'

class TouchDiagnostic:
    def __init__(self, eve):
        self.eve = eve
        
        # Touch state
        self.touch_active = False
        self.previous_touch_active = False
        self.current_touch_x = 0
        self.current_touch_y = 0
        
        # Store recent touch points for analysis
        self.recent_touches = []
        self.max_touches = 10
        
        print(f"Display size: {self.eve.LCD_WIDTH}x{self.eve.LCD_HEIGHT}")
        print("Touch diagnostic started")
        print("Touch different areas of the screen to analyze coordinate mapping")
    
    def get_touch_coordinates(self):
        """Read touch coordinates with additional debugging"""
        touch_xy = self.eve.iface.r32(self.eve.defs.EVE_REG_CTOUCH_TOUCH0_XY)
        
        # Extract X and Y coordinates
        touch_x = (touch_xy >> 16) & 0xFFFF
        touch_y = touch_xy & 0xFFFF
        
        # Check if touch is valid
        if (touch_xy & 0x8000) != 0:
            return None, None, touch_xy
        
        return touch_x, touch_y, touch_xy
    
    def handle_touch_events(self):
        """Handle touch events with detailed logging"""
        touch_x, touch_y, raw_value = self.get_touch_coordinates()
        
        # Update touch state
        self.previous_touch_active = self.touch_active
        self.touch_active = touch_x is not None and touch_y is not None
        
        if self.touch_active:
            self.current_touch_x = touch_x
            self.current_touch_y = touch_y
        
        if self.touch_active and not self.previous_touch_active:
            # TOUCH START
            touch_info = {
                'x': touch_x,
                'y': touch_y,
                'raw': raw_value,
                'timestamp': time.time()
            }
            self.recent_touches.append(touch_info)
            
            # Keep only recent touches
            if len(self.recent_touches) > self.max_touches:
                self.recent_touches.pop(0)
            
            # Analyze touch position relative to screen
            x_percent = (touch_x / self.eve.LCD_WIDTH) * 100 if self.eve.LCD_WIDTH > 0 else 0
            y_percent = (touch_y / self.eve.LCD_HEIGHT) * 100 if self.eve.LCD_HEIGHT > 0 else 0
            
            print(f"TOUCH at ({touch_x}, {touch_y}) = ({x_percent:.1f}%, {y_percent:.1f}%) raw=0x{raw_value:08X}")
    
    def draw_coordinate_grid(self):
        """Draw a reference grid to help with calibration"""
        # Draw coordinate reference lines
        self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(200, 200, 200))  # Light gray
        
        # Vertical lines every 100 pixels
        for x in range(0, self.eve.LCD_WIDTH, 100):
            self.eve.cocmd.line(x, 0, x, self.eve.LCD_HEIGHT, 1)
        
        # Horizontal lines every 32 pixels (fits in 128 height)
        for y in range(0, self.eve.LCD_HEIGHT, 32):
            self.eve.cocmd.line(0, y, self.eve.LCD_WIDTH, y, 1)
    
    def draw_corner_markers(self):
        """Draw markers at screen corners for reference"""
        marker_size = 20
        
        # Corner squares
        self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(255, 0, 255))  # Magenta
        
        # Top-left
        self.eve.cocmd.filled_rectangle(0, 0, marker_size, marker_size)
        
        # Top-right  
        self.eve.cocmd.filled_rectangle(self.eve.LCD_WIDTH - marker_size, 0, 
                                       self.eve.LCD_WIDTH, marker_size)
        
        # Bottom-left
        self.eve.cocmd.filled_rectangle(0, self.eve.LCD_HEIGHT - marker_size, 
                                       marker_size, self.eve.LCD_HEIGHT)
        
        # Bottom-right
        self.eve.cocmd.filled_rectangle(self.eve.LCD_WIDTH - marker_size, 
                                       self.eve.LCD_HEIGHT - marker_size,
                                       self.eve.LCD_WIDTH, self.eve.LCD_HEIGHT)
    
    def draw_center_crosshair(self):
        """Draw crosshair at screen center"""
        center_x = self.eve.LCD_WIDTH // 2
        center_y = self.eve.LCD_HEIGHT // 2
        size = 30
        
        self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(0, 0, 255))  # Blue
        
        # Horizontal line
        self.eve.cocmd.line(center_x - size, center_y, center_x + size, center_y, 3)
        
        # Vertical line  
        self.eve.cocmd.line(center_x, center_y - size, center_x, center_y + size, 3)
    
    def add_to_display_list(self):
        """Add all diagnostic elements to display"""
        
        # Draw reference grid
        self.draw_coordinate_grid()
        
        # Draw corner markers
        self.draw_corner_markers()
        
        # Draw center crosshair
        self.draw_center_crosshair()
        
        # Show current touch position
        if self.touch_active:
            # Large red circle at touch point
            self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(255, 0, 0))
            self.eve.cocmd.point(self.current_touch_x << 4, self.current_touch_y << 4, 12 << 4)
            
            # Draw crosshair at touch point
            self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(0, 255, 0))  # Green
            size = 15
            self.eve.cocmd.line(self.current_touch_x - size, self.current_touch_y, 
                               self.current_touch_x + size, self.current_touch_y, 2)
            self.eve.cocmd.line(self.current_touch_x, self.current_touch_y - size, 
                               self.current_touch_x, self.current_touch_y + size, 2)
        
        # Show recent touch points as small dots
        self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(255, 255, 0))  # Yellow
        for i, touch in enumerate(self.recent_touches):
            if touch != self.recent_touches[-1] if self.recent_touches else None:  # Don't duplicate current
                alpha = int(255 * (i / len(self.recent_touches)))  # Fade older touches
                self.eve.cocmd.point(touch['x'] << 4, touch['y'] << 4, 6 << 4)
        
        # Status text
        self.eve.buffer_cocmd_add(self.eve.defs.EVE_ENC_COLOR_RGB(0, 0, 0))  # Black
        
        if self.touch_active:
            # Current coordinates
            coord_text = f"Touch: ({self.current_touch_x}, {self.current_touch_y})"
            self.eve.cocmd.text(5, 5, 26, 0, coord_text)
            
            # Percentage position
            x_pct = (self.current_touch_x / self.eve.LCD_WIDTH) * 100
            y_pct = (self.current_touch_y / self.eve.LCD_HEIGHT) * 100
            pct_text = f"Position: {x_pct:.1f}%, {y_pct:.1f}%"
            self.eve.cocmd.text(5, 25, 26, 0, pct_text)
        else:
            self.eve.cocmd.text(5, 5, 26, 0, "Touch corners and center")
            self.eve.cocmd.text(5, 25, 26, 0, "Check coordinate accuracy")
        
        # Display info
        display_text = f"Display: {self.eve.LCD_WIDTH}x{self.eve.LCD_HEIGHT}"
        self.eve.cocmd.text(5, 45, 26, 0, display_text)
        
        # Touch count
        touch_count_text = f"Touches logged: {len(self.recent_touches)}"
        self.eve.cocmd.text(5, 65, 26, 0, touch_count_text)

############################################################################

# MAIN PROGRAM

# Read brightness
brightness = 50
if len(sys.argv) == 2:
    brightness = int(sys.argv[1])
    if brightness > 100: brightness = 100
    if brightness < 0: brightness = 0

print("brightness: {} pct".format(brightness))
brightness = int((brightness / 100.0) * 128.0)

# Initialize EVE
eve = cfeve(CFA_MODULE, CFA_MODULE_INTERFACE)
eve.set_backlight(brightness)

# Force touch calibration if resistive
if eve.module.TOUCH_RESISTIVE == True:
    print("Resistive touch detected - running calibration...")
    eve.cocmd.manual_calibrate()

# Set up touch mode
eve.iface.w8(eve.defs.EVE_REG_CTOUCH_EXTENDED, 0x00)

# Read and display touch configuration
touch_mode = eve.iface.r8(eve.defs.EVE_REG_TOUCH_MODE)
print(f"Touch mode: 0x{touch_mode:02X}")

# Initialize diagnostic
app = TouchDiagnostic(eve)

print("\nTouch Calibration Diagnostic Started")
print("1. Touch the MAGENTA corner squares")
print("2. Touch the BLUE center crosshair") 
print("3. Touch around the grid lines")
print("4. Report if RED circles appear where you touch")
print("Press Ctrl+C to exit")

loop_count = 0

try:
    while True:
        # Handle touch
        app.handle_touch_events()
        
        # Setup display
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CMD_DLSTART)
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CLEAR_COLOR_RGB(255, 255, 255))
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CLEAR(1, 1, 1))
        
        # Draw diagnostic elements
        app.add_to_display_list()
        
        # Finish display
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_DISPLAY())
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CMD_SWAP)
        eve.buffer_cocmd_flush()
        eve.update_fifo()
        eve.fifo_wait_until_empty()
        
        loop_count += 1
        if loop_count % 100 == 0:
            print(f"Loop {loop_count} - Recent touches: {len(app.recent_touches)}")

except KeyboardInterrupt:
    print("\nTouch diagnostic completed")
    print("Recent touch analysis:")
    for i, touch in enumerate(app.recent_touches):
        x_pct = (touch['x'] / eve.LCD_WIDTH) * 100
        y_pct = (touch['y'] / eve.LCD_HEIGHT) * 100
        print(f"  {i+1}: ({touch['x']:3d}, {touch['y']:3d}) = ({x_pct:5.1f}%, {y_pct:5.1f}%)")

############################################################################
