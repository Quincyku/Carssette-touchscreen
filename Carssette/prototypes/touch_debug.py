#!/usr/bin/env python3
import sys
import time
import os

# Add the eve_library to the Python path so we can import it
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'eve_library'))

from py_cfeve import cfeve

# EVE module configuration (same as demo_bounce)
CFA_MODULE = 'CFAF480128A0-039TC-A1'
CFA_MODULE_INTERFACE = 'rpispi'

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

print(f"Display initialized!")
print(f"Display size: {eve.LCD_WIDTH}x{eve.LCD_HEIGHT}")

# Calibrate if needed
if eve.module.TOUCH_RESISTIVE == True:
    eve.cocmd.manual_calibrate()

# Set up extended touch mode for better touch handling
eve.iface.w8(eve.defs.EVE_REG_CTOUCH_EXTENDED, 0x00)

print("Touch Debug Started")
print("Touch the screen to see coordinates")
print("Press Ctrl+C to exit")

def get_touch_coordinates():
    """Read touch coordinates from EVE chip"""
    # Read the touch register
    touch_xy = eve.iface.r32(eve.defs.EVE_REG_CTOUCH_TOUCH0_XY)
    
    # Extract X and Y coordinates
    touch_x = (touch_xy >> 16) & 0xFFFF
    touch_y = touch_xy & 0xFFFF
    
    # Check if touch is valid (bit 15 set means no touch)
    if (touch_xy & 0x8000) != 0:
        return None, None
    
    return touch_x, touch_y

loop_count = 0
last_touch_active = False

try:
    while True:
        # Start the display list
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CMD_DLSTART)
        
        # Set the default clear color to white
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CLEAR_COLOR_RGB(255, 255, 255))
        
        # Clear the screen
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CLEAR(1, 1, 1))
        
        # Get touch coordinates
        touch_x, touch_y = get_touch_coordinates()
        touch_active = touch_x is not None and touch_y is not None
        
        # Draw some reference squares
        # Red square at (50, 50)
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_COLOR_RGB(255, 0, 0))
        eve.cocmd.filled_rectangle(50, 25, 130, 75)  # 80x50 rectangle
        
        # Blue square at (350, 50) 
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_COLOR_RGB(0, 0, 255))
        eve.cocmd.filled_rectangle(350, 25, 430, 75)  # 80x50 rectangle
        
        # Draw touch info
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_COLOR_RGB(0, 0, 0))  # Black text
        eve.cocmd.text(10, 10, 26, 0, f"Display: {eve.LCD_WIDTH}x{eve.LCD_HEIGHT}")
        
        if touch_active:
            eve.cocmd.text(10, 100, 26, 0, f"Touch: ({touch_x}, {touch_y})")
            
            # Draw a circle at touch point
            eve.buffer_cocmd_add(eve.defs.EVE_ENC_COLOR_RGB(0, 255, 0))  # Green
            eve.cocmd.point(touch_x << 4, touch_y << 4, 8 << 4)
            
            if not last_touch_active:
                print(f"Touch started at: ({touch_x}, {touch_y})")
        else:
            eve.cocmd.text(10, 100, 26, 0, "No touch detected")
            if last_touch_active:
                print("Touch ended")
        
        last_touch_active = touch_active
        
        # Instruct the graphics processor to show the list
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_DISPLAY())
        
        # Make this list active
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_CMD_SWAP)
        
        # Flush the cocmd buffer
        eve.buffer_cocmd_flush()
        
        # Update the ring buffer pointer so the graphics processor starts executing
        eve.update_fifo()
        
        # Wait until display list is empty before continuing
        eve.fifo_wait_until_empty()
        
        # Small delay
        time.sleep(0.02)

except KeyboardInterrupt:
    print("\nExiting Touch Debug...")

############################################################################
