# --- 1. Imports ---
import os
import sys
import threading
import time
import winsound
import json
import winreg
import psutil
import pystray
import customtkinter as ctk
from tkinter import filedialog
from PIL import Image

# Main Application Class
class Battery_Alert(ctk.CTk):
    def __init__(self):
        super().__init__() 
        
        #Asset Configuration
        # This finds the folder where the script/exe is currently running
        self.base_path = os.path.dirname(sys.executable) 
        
        # --- Config Path ---
        self.config_file = os.path.join(self.base_path, "config.json")

        
        # Maps files to the current folder so it works on any machine
        self.icon_path = os.path.join(self.base_path, "icon.png")
        self.shields_down = os.path.join(self.base_path, "ShieldsDown.wav")
        self.regen_sound = os.path.join(self.base_path, "ShieldsRegen.wav")

        # Window Configuration
        self.title("Battery Alert")
        self.geometry("400x450")
        self.protocol("WM_DELETE_WINDOW", self.hide_window)

        # Dropdown Menu
        self.sound_label = ctk.CTkLabel(self, text="Sound Profile")
        self.sound_label.pack()
        
        self.sound_option = ctk.CTkOptionMenu(self, 
                                             values=["Halo (Default)", "Classic Beep", "Select Your Own"], 
                                             command=self.set_preset)
        self.sound_option.pack(pady=10)

        # Application State
        self.is_running = False
        self.low_pct = 20
        self.app_name = "BatteryAlert"
        
        # Self start up
        self.startup_var = ctk.BooleanVar(value=self.check_startup_status())

        # Start up switch variable
        self.startup_switch = ctk.CTkSwitch(
            self, 
            text="Run at Startup", 
            variable=self.startup_var, 
            command=self.toggle_startup
        )
        self.startup_switch.pack(pady=20)

        self.last_low_alert_time = 0

        # UI Elements
        self.label = ctk.CTkLabel(self, text="Battery Alert System", font=("Arial", 20))
        self.label.pack(pady=20)

        self.btn_low = ctk.CTkButton(self, text="Set Low Power Sound", command=self.pick_low_sound)

        self.btn_regen = ctk.CTkButton(self, text="Set Regen Sound", command=self.pick_regen_sound)

        self.btn_toggle = ctk.CTkButton(self, text="Start Monitor", fg_color="green", command=self.toggle_monitor)
        self.btn_toggle.pack(pady=20)

        self.slider_label = ctk.CTkLabel(self, text=f"Alert at: {self.low_pct}%")
        self.slider_label.pack(pady=(20, 0))

        self.slider = ctk.CTkSlider(self, from_=5, to=50, command=self.update_pct)
        self.slider.set(self.low_pct) 
        self.slider.pack(pady=10)

        # Battery Percentage Label
        self.battery_label = ctk.CTkLabel(self, text="Battery: --%", font=("Arial", 16))
        self.battery_label.pack(pady=5)
        self.update_battery_display() # Start the loop

        # Load Saved Settings
        self.load_settings()

        if "--silent" in sys.argv:
            self.after(100, self.hide_window)

    def set_preset(self, choice):
        if choice == "Halo (Default)":
            self.shields_down = os.path.join(self.base_path, "ShieldsDown.wav")
            self.regen_sound = os.path.join(self.base_path, "ShieldsRegen.wav")
            self.btn_low.pack_forget()
            self.btn_regen.pack_forget()
            
        elif choice == "Classic Beep":
            self.shields_down = "SystemHand" 
            self.regen_sound = "SystemQuestion"
            # Hide the custom buttons if they were visible
            self.btn_low.pack_forget()
            self.btn_regen.pack_forget()
            
        elif choice == "Select Your Own":
            # Show the buttons specifically for manual selection
            # Pack them before the toggle button to keep the layout clean
            self.btn_low.pack(pady=5, before=self.btn_toggle)
            self.btn_regen.pack(pady=5, before=self.btn_toggle)

    def check_startup_status(self):
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
            winreg.QueryValueEx(key, self.app_name)
            winreg.CloseKey(key)
            return True
        except:
            return False

    def toggle_startup(self):
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        if self.startup_var.get():
            # Creates the command: python.exe "your_script.py" --silent
            executable = sys.executable.replace("python.exe", "pythonw.exe")
            cmd = f'"{executable}" "{os.path.abspath(__file__)}" --silent'
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
            winreg.SetValueEx(key, self.app_name, 0, winreg.REG_SZ, cmd)
            winreg.CloseKey(key)
        else:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
            try:
                winreg.DeleteValue(key, self.app_name)
            except:
                pass
            winreg.CloseKey(key)

    def save_settings(self):
        """Saves current paths and percentage to a JSON file."""
        data = {
            "low_pct": self.low_pct,
            "shields_down": self.shields_down,
            "regen_sound": self.regen_sound,
            "preset": self.sound_option.get(),
            "monitor_on": self.is_running
        }
        with open(self.config_file, "w") as f:
            json.dump(data, f)

    def load_settings(self):
        """Loads settings from the JSON file if it exists."""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r") as f:
                    data = json.load(f)
                    
                    # 1. Load the data into variables
                    self.low_pct = data.get("low_pct", 20)
                    self.shields_down = data.get("shields_down", self.shields_down)
                    self.regen_sound = data.get("regen_sound", self.regen_sound)
                    
                    # 2. Update the UI elements
                    self.slider.set(self.low_pct)
                    self.slider_label.configure(text=f"Alert at: {self.low_pct}%")
                    
                    # Set the dropdown and trigger the show/hide button logic
                    preset_choice = data.get("preset", "Halo (Default)")
                    self.sound_option.set(preset_choice)
                    self.set_preset(preset_choice)
                    
                    # 3. Auto-start the monitor if it was on last time
                    saved_monitor = data.get("monitor_on", False)
                    if saved_monitor:
                        # Wait 500ms (0.5 seconds) then run toggle_monitor
                        self.after(500, self.toggle_monitor)
                        
            except Exception as e:
                print(f"DEBUG: Could not load config: {e}")

    # System Tray Logic
    def hide_window(self):
        self.withdraw()
        self.create_tray_icon()

    def show_window(self, icon, item):
        icon.stop()
        self.deiconify()

    def quit_app(self, icon, item):
        icon.stop()
        self.is_running = False
        self.destroy()

    def create_tray_icon(self):
        # Open image using the portable path defined in __init__
        image = Image.open(self.icon_path)
        
        menu = (
            pystray.MenuItem('Show Monitor', self.show_window),
            pystray.MenuItem('Stop Monitor', self.quit_app),
        )
        self.icon = pystray.Icon("Battery Alert", image, "Battery Alert", menu)
        threading.Thread(target=self.icon.run, daemon=True).start()

    # --- UI Event Handlers ---
    def update_pct(self, value):
        self.low_pct = int(value)
        self.slider_label.configure(text=f"Alert at: {self.low_pct}%")
        self.save_settings()

    def pick_low_sound(self):
        path = filedialog.askopenfilename(filetypes=[("Audio Files", "*.wav")])
        if path:
            self.shields_down = path
            self.save_settings()

    def pick_regen_sound(self):
        path = filedialog.askopenfilename(filetypes=[("Audio Files", "*.wav")])
        if path:
            self.regen_sound = path
            self.save_settings()

    def update_battery_display(self):
        """Updates the live battery percentage label every 5 seconds."""
        battery = psutil.sensors_battery()
        if battery:
            plugged = " (Charging)" if battery.power_plugged else ""
            self.battery_label.configure(text=f"Battery: {battery.percent}%{plugged}")
        self.after(5000, self.update_battery_display)

    # Background Engine 
    def toggle_monitor(self):
        if not self.is_running:
            self.is_running = True
            self.btn_toggle.configure(text="Stop Monitor", fg_color="red")
            threading.Thread(target=self.monitor_loop, daemon=True).start()
        else:
            self.is_running = False
            self.btn_toggle.configure(text="Start Monitor", fg_color="green")
        
        self.save_settings()
            
    def monitor_loop(self):
        battery = psutil.sensors_battery()
        was_plugged = battery.power_plugged if battery else False
        
        while self.is_running:
            battery = psutil.sensors_battery()
            if not battery:
                time.sleep(1)
                continue

            is_plugged = battery.power_plugged
            current_time = time.time() # Get the current time in seconds

            # REGEN LOGIC (Always checked)
            if is_plugged and not was_plugged:
                winsound.PlaySound(self.regen_sound, winsound.SND_FILENAME | winsound.SND_ASYNC)
                # We reset the alert timer so it can warn again if unplugged later
                self.last_low_alert_time = 0 
            
            # LOW BATTERY LOGIC
            elif not is_plugged and battery.percent <= self.low_pct:
                # Check if 300 seconds (5 mins) have passed since the last alert
                if current_time - self.last_low_alert_time > 300:
                    winsound.PlaySound(self.shields_down, winsound.SND_FILENAME | winsound.SND_ASYNC)
                    self.last_low_alert_time = current_time # Start the lockout timer

            was_plugged = is_plugged
            time.sleep(1) # The loop itself only sleeps for 1 second

# Execution
if __name__ == "__main__":
    try:
        app = Battery_Alert()
        app.mainloop()
    except KeyboardInterrupt:
        print("Application closed by user.")
        os._exit(0)