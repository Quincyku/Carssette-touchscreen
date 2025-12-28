#!/usr/bin/env python3
"""
Drag Test - Simple red rectangle drag demo for 240x320 EVE touchscreen.

Touch the screen to drag the red rectangle anywhere on the display.
Uses iPhone-style direct tracking with jump rejection.
"""
import sys
import os
import time

# Add the eve_library to the Python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'eve_library'))

from py_cfeve import cfeve

# EVE module configuration for 240x320 capacitive touchscreen
CFA_MODULE = 'CFAF240320A0-024SC-A1-1'
CFA_MODULE_INTERFACE = 'rpispi'

# Rectangle configuration
RECT_SIZE = 60
RED_COLOR = (255, 0, 0)
BLUE_COLOR = (0, 0, 255)

# Max pixels a finger can move in one frame (jump rejection threshold)
MAX_JUMP = 80

# Timeout for EVE fifo wait (seconds) - prevents infinite hang
FIFO_TIMEOUT = 0.1


def fifo_wait_with_timeout(eve, timeout=FIFO_TIMEOUT):
    """Wait for EVE command buffer to empty, with timeout to prevent freezes."""
    start = time.perf_counter()
    cmdbuffer_wr = eve.iface.r16(eve.defs.EVE_REG_CMD_WRITE)
    while eve.iface.r16(eve.defs.EVE_REG_CMD_READ) != cmdbuffer_wr:
        if time.perf_counter() - start > timeout:
            # Timeout - EVE might be stuck, skip this wait
            return False
        # Smaller sleep for better responsiveness (was 5ms in library)
        time.sleep(0.001)
    return True


def get_touch(eve, debug=False):
    """Read touch coordinates from EVE chip. Returns (x, y, raw_value) or (None, None, raw_value) if no touch."""
    touch_xy = eve.iface.r32(eve.defs.EVE_REG_CTOUCH_TOUCH0_XY)
    touch_x = (touch_xy >> 16) & 0xFFFF
    touch_y = touch_xy & 0xFFFF
    
    # EVE returns 0x8000 for coordinates when no touch is detected.
    # Check if EITHER coordinate has the invalid indicator (bit 15 set / value >= 0x8000)
    if touch_x >= 0x8000 or touch_y >= 0x8000:
        if debug:
            print(f"[NO TOUCH] raw=0x{touch_xy:08X} x={touch_x} y={touch_y}")
        return None, None, touch_xy
    
    # Valid touch - clamp to screen bounds
    raw_x, raw_y = touch_x, touch_y
    touch_x = min(touch_x, eve.LCD_WIDTH - 1)
    touch_y = min(touch_y, eve.LCD_HEIGHT - 1)
    return touch_x, touch_y, touch_xy


def draw_frame(eve, red_x, red_y, blue_x, blue_y, debug_info=None):
    """Draw one frame: white background with red and blue rectangles."""
    eve.buffer_cocmd_add(eve.defs.EVE_ENC_CMD_DLSTART)
    eve.buffer_cocmd_add(eve.defs.EVE_ENC_CLEAR_COLOR_RGB(255, 255, 255))
    eve.buffer_cocmd_add(eve.defs.EVE_ENC_CLEAR(1, 1, 1))
    
    # Draw red rectangle
    eve.buffer_cocmd_add(eve.defs.EVE_ENC_COLOR_RGB(*RED_COLOR))
    eve.cocmd.filled_rectangle(red_x, red_y, red_x + RECT_SIZE, red_y + RECT_SIZE)
    
    # Draw blue rectangle
    eve.buffer_cocmd_add(eve.defs.EVE_ENC_COLOR_RGB(*BLUE_COLOR))
    eve.cocmd.filled_rectangle(blue_x, blue_y, blue_x + RECT_SIZE, blue_y + RECT_SIZE)
    
    # Draw debug info on screen
    if debug_info:
        eve.buffer_cocmd_add(eve.defs.EVE_ENC_COLOR_RGB(0, 0, 0))  # Black text
        eve.cocmd.text(5, 5, 26, 0, f"FPS: {debug_info['fps']:.1f}")
        if debug_info['touching']:
            eve.buffer_cocmd_add(eve.defs.EVE_ENC_COLOR_RGB(0, 200, 0))
            eve.cocmd.text(5, 25, 26, 0, f"Dragging: {debug_info['dragging']}")
        else:
            eve.buffer_cocmd_add(eve.defs.EVE_ENC_COLOR_RGB(150, 150, 150))
            eve.cocmd.text(5, 25, 26, 0, "TOUCH: NO")
    
    eve.buffer_cocmd_add(eve.defs.EVE_ENC_DISPLAY())
    eve.buffer_cocmd_add(eve.defs.EVE_ENC_CMD_SWAP)
    eve.buffer_cocmd_flush()
    eve.update_fifo()


def main():
    # Parse brightness from command line (0-100%)
    brightness = 50
    if len(sys.argv) == 2:
        brightness = max(0, min(100, int(sys.argv[1])))
    brightness_val = int((brightness / 100.0) * 128.0)
    
    print(f"Drag Test - 240x320 EVE Touchscreen")
    print(f"Brightness: {brightness}%")
    
    # Initialize EVE display
    eve = cfeve(CFA_MODULE, CFA_MODULE_INTERFACE)
    eve.set_backlight(brightness_val)
    
    # Calibrate if resistive touch (capacitive doesn't need it)
    if eve.module.TOUCH_RESISTIVE:
        eve.cocmd.manual_calibrate()
    
    # Set touch mode
    eve.iface.w8(eve.defs.EVE_REG_CTOUCH_EXTENDED, 0x00)
    
    # Initialize rectangle positions
    half = RECT_SIZE // 2
    # Red rectangle - upper area
    red_x = (eve.LCD_WIDTH - RECT_SIZE) // 2
    red_y = 50
    # Blue rectangle - lower area  
    blue_x = (eve.LCD_WIDTH - RECT_SIZE) // 2
    blue_y = eve.LCD_HEIGHT - RECT_SIZE - 50
    
    print(f"Screen: {eve.LCD_WIDTH}x{eve.LCD_HEIGHT}")
    print(f"Red rectangle at ({red_x}, {red_y})")
    print(f"Blue rectangle at ({blue_x}, {blue_y})")
    print("Touch inside a rectangle to drag it. Press Ctrl+C to exit.")
    
    # Touch state - track which rectangle is being dragged (None, 'red', or 'blue')
    dragging = None
    last_x = 0
    last_y = 0
    
    # Debug timing
    frame_count = 0
    fps_start = time.perf_counter()
    fps = 0.0
    touch_ms = 0.0
    render_ms = 0.0
    wait_ms = 0.0
    
    try:
        while True:
            # Time the touch read
            t0 = time.perf_counter()
            touch_x, touch_y, raw_xy = get_touch(eve)
            touching = touch_x is not None
            t1 = time.perf_counter()
            touch_ms = (t1 - t0) * 1000
            
            if touching:
                if dragging is None:
                    # Check if touch is inside red rectangle
                    if (red_x <= touch_x <= red_x + RECT_SIZE and
                        red_y <= touch_y <= red_y + RECT_SIZE):
                        dragging = 'red'
                        last_x = touch_x
                        last_y = touch_y
                        print(f"[DRAG START RED] touch=({touch_x},{touch_y}) rect=({red_x},{red_y})")
                    # Check if touch is inside blue rectangle
                    elif (blue_x <= touch_x <= blue_x + RECT_SIZE and
                          blue_y <= touch_y <= blue_y + RECT_SIZE):
                        dragging = 'blue'
                        last_x = touch_x
                        last_y = touch_y
                        print(f"[DRAG START BLUE] touch=({touch_x},{touch_y}) rect=({blue_x},{blue_y})")
                
                # Process movement if dragging something
                if dragging is not None:
                    dx = touch_x - last_x
                    dy = touch_y - last_y
                    
                    # Simple jump rejection
                    if abs(dx) <= MAX_JUMP and abs(dy) <= MAX_JUMP:
                        if dragging == 'red':
                            red_x = max(0, min(touch_x - half, eve.LCD_WIDTH - RECT_SIZE))
                            red_y = max(0, min(touch_y - half, eve.LCD_HEIGHT - RECT_SIZE))
                        else:  # blue
                            blue_x = max(0, min(touch_x - half, eve.LCD_WIDTH - RECT_SIZE))
                            blue_y = max(0, min(touch_y - half, eve.LCD_HEIGHT - RECT_SIZE))
                    else:
                        print(f"[JUMP REJECTED] touch=({touch_x},{touch_y}) last=({last_x},{last_y}) delta=({dx},{dy})")
                    
                    last_x = touch_x
                    last_y = touch_y
                
            elif dragging is not None:
                # Touch ended
                print(f"[DRAG END {dragging.upper()}]")
                dragging = None
            
            # Time the render
            t2 = time.perf_counter()
            debug_info = {
                'fps': fps,
                'touching': touching,
                'dragging': dragging if dragging else 'None'
            }
            draw_frame(eve, red_x, red_y, blue_x, blue_y, debug_info)
            t3 = time.perf_counter()
            render_ms = (t3 - t2) * 1000
            
            # Time the wait (with timeout to prevent freezes)
            fifo_wait_with_timeout(eve)
            t4 = time.perf_counter()
            wait_ms = (t4 - t3) * 1000
            
            # Calculate FPS every 10 frames
            frame_count += 1
            if frame_count >= 10:
                fps = frame_count / (time.perf_counter() - fps_start)
                fps_start = time.perf_counter()
                frame_count = 0
            
    except KeyboardInterrupt:
        print("\nExiting...")


if __name__ == '__main__':
    main()
