import os
import cv2
import time
import json
import threading
import sqlite3
import numpy as np
from datetime import datetime
import face_recognition
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

# Import application modules
import database
import utils
import liveness
import recognize_user
import register_user
import logger

# Configure CustomTkinter
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class VideoStream:
    def __init__(self, src=0):
        """
        Thread-safe wrapper for OpenCV VideoCapture to ensure high framerates
        without blocking the CustomTkinter GUI.
        """
        self.stream = cv2.VideoCapture(src)
        if not self.stream.isOpened():
            raise RuntimeError("Unable to access the webcam.")
            
        self.grabbed, self.frame = self.stream.read()
        self.started = False
        self.read_lock = threading.Lock()

    def start(self):
        if self.started:
            return self
        self.started = True
        self.thread = threading.Thread(target=self.update, args=())
        self.thread.daemon = True
        self.thread.start()
        return self

    def update(self):
        while self.started:
            grabbed, frame = self.stream.read()
            if grabbed:
                with self.read_lock:
                    self.grabbed = grabbed
                    self.frame = frame
            else:
                time.sleep(0.01)

    def read(self):
        with self.read_lock:
            if self.frame is not None:
                return self.grabbed, self.frame.copy()
            return self.grabbed, None

    def stop(self):
        self.started = False
        if hasattr(self, 'thread') and self.thread.is_alive():
            self.thread.join(timeout=1.0)
        if self.stream.isOpened():
            self.stream.release()


class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Initialize SQLite database
        database.initialize_database()

        # Window settings
        self.title("NHAI Datalake 3.0 - Offline Facial Recognition & Liveness System")
        self.geometry("1100x700")
        self.minsize(1000, 650)
        
        # Color Theme Definitions (NHAI theme)
        self.BG_DARK = "#0d1b2a"
        self.BG_CARD = "#1b263b"
        self.ACCENT_GOLD = "#e0a96d"
        self.ACCENT_BLUE = "#415a77"
        self.TEXT_LIGHT = "#f8f9fa"
        self.TEXT_MUTED = "#e0e1dd"
        self.COLOR_GREEN = "#2ec4b6"
        self.COLOR_RED = "#e71d36"
        
        # Apply window background
        self.configure(fg_color=self.BG_DARK)

        # Configure Grid Layout (1 row, 2 columns: Sidebar & Main Container)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # Setup side navigation panel
        self.setup_sidebar()

        # Setup main views container
        self.container = ctk.CTkFrame(self, fg_color=self.BG_DARK, corner_radius=0)
        self.container.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        # Initialize subviews
        self.frames = {}
        for F in (HomeFrame, RegisterFrame, VerifyFrame, LogsFrame):
            page_name = F.__name__
            frame = F(parent=self.container, controller=self)
            self.frames[page_name] = frame
            frame.grid(row=0, column=0, sticky="nsew")

        # Show Home Screen first
        self.show_frame("HomeFrame")

    def setup_sidebar(self):
        # Sidebar Container
        self.sidebar_frame = ctk.CTkFrame(self, width=240, corner_radius=0, fg_color="#0b132b")
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(5, weight=1)

        # Header Title (NHAI brand feel)
        self.logo_label = ctk.CTkLabel(
            self.sidebar_frame, 
            text="NHAI SYSTEM", 
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=self.ACCENT_GOLD
        )
        self.logo_label.grid(row=0, column=0, padx=20, pady=(30, 5))

        self.sub_logo_label = ctk.CTkLabel(
            self.sidebar_frame, 
            text="Datalake 3.0 Verification", 
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#5c677d"
        )
        self.sub_logo_label.grid(row=1, column=0, padx=20, pady=(0, 30))

        # Nav Buttons
        self.btn_home = ctk.CTkButton(
            self.sidebar_frame, text="Dashboard", 
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent", hover_color=self.ACCENT_BLUE, anchor="w",
            command=lambda: self.show_frame("HomeFrame")
        )
        self.btn_home.grid(row=2, column=0, padx=20, pady=10, sticky="ew")

        self.btn_register = ctk.CTkButton(
            self.sidebar_frame, text="Register User", 
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent", hover_color=self.ACCENT_BLUE, anchor="w",
            command=lambda: self.show_frame("RegisterFrame")
        )
        self.btn_register.grid(row=3, column=0, padx=20, pady=10, sticky="ew")

        self.btn_verify = ctk.CTkButton(
            self.sidebar_frame, text="Verify Identity", 
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent", hover_color=self.ACCENT_BLUE, anchor="w",
            command=lambda: self.show_frame("VerifyFrame")
        )
        self.btn_verify.grid(row=4, column=0, padx=20, pady=10, sticky="ew")

        self.btn_logs = ctk.CTkButton(
            self.sidebar_frame, text="View Logs", 
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent", hover_color=self.ACCENT_BLUE, anchor="w",
            command=lambda: self.show_frame("LogsFrame")
        )
        self.btn_logs.grid(row=5, column=0, padx=20, pady=10, sticky="ew")

        # Exit Button at bottom
        self.btn_exit = ctk.CTkButton(
            self.sidebar_frame, text="Exit Application", 
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#e63946", hover_color="#c1121f", text_color="#ffffff",
            command=self.quit_app
        )
        self.btn_exit.grid(row=6, column=0, padx=20, pady=30, sticky="ew")

    def show_frame(self, page_name):
        """
        Transition views by raising selected frame. Safe camera teardown is enforced.
        """
        # Teardown active camera tasks from other frames before switching
        for name, frame in self.frames.items():
            if name != page_name and hasattr(frame, 'stop_camera'):
                frame.stop_camera()

        # Lift selected frame
        frame = self.frames[page_name]
        frame.tkraise()
        
        # Trigger entry refresh callbacks
        if hasattr(frame, 'on_show'):
            frame.on_show()

    def quit_app(self):
        # Gracefully shut down active cameras
        for frame in self.frames.values():
            if hasattr(frame, 'stop_camera'):
                frame.stop_camera()
        self.destroy()


class HomeFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color=controller.BG_DARK, corner_radius=0)
        self.controller = controller
        
        # Grid layout
        self.grid_columnconfigure((0, 1), weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header Title
        self.title_lbl = ctk.CTkLabel(
            self, text="NHAI Offline Face Verification Portal",
            font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"),
            text_color=controller.TEXT_LIGHT
        )
        self.title_lbl.grid(row=0, column=0, columnspan=2, padx=10, pady=(10, 5), sticky="w")

        self.desc_lbl = ctk.CTkLabel(
            self, text="Lightweight, edge-computed biometric authentication and liveness validation engine.",
            font=ctk.CTkFont(size=14), text_color="#8d99ae"
        )
        self.desc_lbl.grid(row=1, column=0, columnspan=2, padx=10, pady=(0, 25), sticky="w")

        # Stats Cards
        # Card 1: Registered Users Count
        self.card_users = ctk.CTkFrame(self, fg_color=controller.BG_CARD, corner_radius=12)
        self.card_users.grid(row=2, column=0, padx=15, pady=15, sticky="nsew")
        self.card_users.grid_rowconfigure((0, 1), weight=1)
        self.card_users.grid_columnconfigure(0, weight=1)
        
        self.lbl_users_title = ctk.CTkLabel(
            self.card_users, text="ENROLLED PROFILES", font=ctk.CTkFont(size=12, weight="bold"),
            text_color=controller.ACCENT_GOLD
        )
        self.lbl_users_title.grid(row=0, column=0, pady=(20, 5))
        
        self.lbl_users_count = ctk.CTkLabel(
            self.card_users, text="0", font=ctk.CTkFont(size=44, weight="bold"),
            text_color=controller.TEXT_LIGHT
        )
        self.lbl_users_count.grid(row=1, column=0, pady=(0, 20))

        # Card 2: Security & Connectivity status
        self.card_sec = ctk.CTkFrame(self, fg_color=controller.BG_CARD, corner_radius=12)
        self.card_sec.grid(row=2, column=1, padx=15, pady=15, sticky="nsew")
        self.card_sec.grid_rowconfigure((0, 1), weight=1)
        self.card_sec.grid_columnconfigure(0, weight=1)
        
        self.lbl_sec_title = ctk.CTkLabel(
            self.card_sec, text="SYSTEM STATUS", font=ctk.CTkFont(size=12, weight="bold"),
            text_color=controller.ACCENT_GOLD
        )
        self.lbl_sec_title.grid(row=0, column=0, pady=(20, 5))
        
        self.lbl_sec_val = ctk.CTkLabel(
            self.card_sec, text="OFFLINE", font=ctk.CTkFont(size=38, weight="bold"),
            text_color=controller.COLOR_GREEN
        )
        self.lbl_sec_val.grid(row=1, column=0, pady=(0, 20))

        # Footer Panel: Overview / instructions
        self.panel_info = ctk.CTkFrame(self, fg_color="#102a43", corner_radius=12)
        self.panel_info.grid(row=3, column=0, columnspan=2, padx=15, pady=15, sticky="nsew")
        
        self.info_title = ctk.CTkLabel(
            self.panel_info, text="NHAI Datalake 3.0 Compliance Details",
            font=ctk.CTkFont(size=16, weight="bold"), text_color=controller.TEXT_LIGHT
        )
        self.info_title.pack(anchor="w", padx=20, pady=(15, 10))
        
        info_txt = (
            "• Zero Network Footprint: All credentials, embeddings, and transaction logs are kept locally.\n"
            "• Anti-Spoofing: System requires an active blink to prevent verification using printed pictures.\n"
            "• JSON Integration Ready: A structured schema is exported to 'exports/verification_results.json' "
            "immediately upon successful verification to facilitate Datalake API uploads."
        )
        self.info_body = ctk.CTkLabel(
            self.panel_info, text=info_txt, font=ctk.CTkFont(size=13),
            text_color="#9fb3c8", justify="left"
        )
        self.info_body.pack(anchor="w", padx=20, pady=(0, 20))

    def on_show(self):
        # Refresh dashboard metrics
        count = database.get_user_count()
        self.lbl_users_count.configure(text=str(count))


class RegisterFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color=controller.BG_DARK, corner_radius=0)
        self.controller = controller
        
        self.registrar = register_user.UserRegistrar()
        self.stream = None
        self.registering = False

        # Left Column: Inputs & Instructions
        self.grid_columnconfigure(0, weight=2)
        self.grid_columnconfigure(1, weight=3)
        self.grid_rowconfigure(0, weight=1)

        self.left_pane = ctk.CTkFrame(self, fg_color=controller.BG_CARD, corner_radius=12)
        self.left_pane.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        
        self.right_pane = ctk.CTkFrame(self, fg_color="#102a43", corner_radius=12)
        self.right_pane.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")

        # Setup Left Panel Inputs
        self.setup_left_panel()

        # Setup Right Panel Camera View
        self.setup_right_panel()

    def setup_left_panel(self):
        # Title
        lbl = ctk.CTkLabel(
            self.left_pane, text="Register Profile", 
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=self.controller.ACCENT_GOLD
        )
        lbl.pack(anchor="w", padx=20, pady=(20, 10))

        desc = ctk.CTkLabel(
            self.left_pane, 
            text="Enrolls a new employee by generating a secure 128D facial template.",
            font=ctk.CTkFont(size=12), text_color="#8d99ae", justify="left", wraplength=200
        )
        desc.pack(anchor="w", padx=20, pady=(0, 20))

        # Fields
        self.lbl_id = ctk.CTkLabel(self.left_pane, text="User ID (e.g. EMP001)", font=ctk.CTkFont(size=12, weight="bold"))
        self.lbl_id.pack(anchor="w", padx=20, pady=(10, 2))
        self.ent_id = ctk.CTkEntry(self.left_pane, placeholder_text="Enter Unique ID", width=220)
        self.ent_id.pack(anchor="w", padx=20, pady=(0, 15))

        self.lbl_name = ctk.CTkLabel(self.left_pane, text="User Name", font=ctk.CTkFont(size=12, weight="bold"))
        self.lbl_name.pack(anchor="w", padx=20, pady=(10, 2))
        self.ent_name = ctk.CTkEntry(self.left_pane, placeholder_text="Enter Full Name", width=220)
        self.ent_name.pack(anchor="w", padx=20, pady=(0, 25))

        # Buttons
        self.btn_submit = ctk.CTkButton(
            self.left_pane, text="Start Camera",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=self.controller.ACCENT_GOLD, hover_color="#d69b5c", text_color="#1b263b",
            command=self.start_registration_session
        )
        self.btn_submit.pack(anchor="w", padx=20, pady=10)

        self.btn_capture = ctk.CTkButton(
            self.left_pane, text="Capture & Register",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=self.controller.COLOR_GREEN, hover_color="#26a69a", text_color="#1b263b",
            command=self.capture_and_register
        )
        self.btn_capture.pack(anchor="w", padx=20, pady=10)
        self.btn_capture.configure(state="disabled")

        self.btn_cancel = ctk.CTkButton(
            self.left_pane, text="Stop Camera",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="transparent", hover_color="#e63946", border_width=1, border_color="#e63946",
            command=self.stop_camera
        )
        self.btn_cancel.pack(anchor="w", padx=20, pady=10)
        self.btn_cancel.configure(state="disabled")

    def setup_right_panel(self):
        self.right_pane.grid_rowconfigure(1, weight=1)
        self.right_pane.grid_columnconfigure(0, weight=1)

        self.lbl_cam_title = ctk.CTkLabel(
            self.right_pane, text="ENROLLMENT LIVE VIEW",
            font=ctk.CTkFont(size=14, weight="bold"), text_color=self.controller.TEXT_LIGHT
        )
        self.lbl_cam_title.grid(row=0, column=0, pady=(15, 5))

        # Camera viewport canvas placeholder label
        self.lbl_cam_canvas = ctk.CTkLabel(
            self.right_pane, text="Camera Stream Off\n\nEnter details and click 'Start Camera' to begin.",
            font=ctk.CTkFont(size=14), fg_color="#0b132b", corner_radius=8
        )
        self.lbl_cam_canvas.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")

        # Registration Feedback Area
        self.lbl_status = ctk.CTkLabel(
            self.right_pane, text="Status: Idle",
            font=ctk.CTkFont(size=13, weight="bold"), text_color="#9fb3c8"
        )
        self.lbl_status.grid(row=2, column=0, pady=5)

        self.progress_bar = ctk.CTkProgressBar(self.right_pane, width=350)
        self.progress_bar.grid(row=3, column=0, pady=(5, 20))
        self.progress_bar.set(0.0)

    def start_registration_session(self):
        user_id = self.ent_id.get().strip()
        user_name = self.ent_name.get().strip()

        if not user_id or not user_name:
            messagebox.showerror("Error", "Please fill in both User ID and User Name.")
            return

        try:
            self.registrar.start_registration(user_id, user_name)
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return

        # Attempt to launch camera
        try:
            self.lbl_status.configure(text="Status: Initializing camera...", text_color="#f5a623")
            self.update() # Refresh layout
            self.stream = VideoStream(src=0).start()
        except Exception as e:
            messagebox.showerror("Camera Error", f"Failed to access camera: {e}")
            self.lbl_status.configure(text="Status: Camera unavailable", text_color=self.controller.COLOR_RED)
            return

        self.registering = True
        self.progress_bar.set(0.0)

        # Disable fields, enable action buttons
        self.ent_id.configure(state="disabled")
        self.ent_name.configure(state="disabled")
        self.btn_submit.configure(state="disabled")
        self.btn_capture.configure(state="normal")
        self.btn_cancel.configure(state="normal")

        # Kick off capture loop
        self.update_registration()

    def update_registration(self):
        if not self.registering:
            return

        grabbed, frame = self.stream.read()
        if not grabbed or frame is None:
            self.after(15, self.update_registration)
            return

        # Check blurriness
        is_blurry, variance = utils.is_image_blurry(frame)
        
        # Check faces
        small = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        if len(small.shape) == 2:
            small_rgb = cv2.cvtColor(small, cv2.COLOR_GRAY2RGB)
        elif small.shape[2] == 4:
            small_rgb = cv2.cvtColor(small, cv2.COLOR_BGRA2RGB)
        else:
            small_rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        small_rgb = np.ascontiguousarray(small_rgb.astype(np.uint8))
        
        try:
            face_locations = face_recognition.face_locations(small_rgb)
        except Exception:
            face_locations = []
        
        # Determine status and color
        if len(face_locations) == 0:
            status_msg = "Status: No face detected. Look at the camera."
            status_color = "#e63946" # Red
            box_color = (0, 0, 255) # BGR Red
        elif len(face_locations) > 1:
            status_msg = "Status: Multiple faces detected. Ensure only one person is visible."
            status_color = "#e63946" # Red
            box_color = (0, 0, 255)
        elif is_blurry:
            status_msg = f"Status: Blurry (Var: {variance:.1f}). Hold steady."
            status_color = "#f5a623" # Orange/Gold
            box_color = (0, 165, 255)
        else:
            status_msg = "Status: Ready to Capture!"
            status_color = self.controller.COLOR_GREEN # Green
            box_color = (0, 255, 0)
            
        self.lbl_status.configure(text=status_msg, text_color=status_color)

        # Draw box on frame
        for top, right, bottom, left in face_locations:
            top *= 2
            right *= 2
            bottom *= 2
            left *= 2
            cv2.rectangle(frame, (left, top), (right, bottom), box_color, 2)
            cv2.putText(
                frame, "ALIGNMENT OK" if not is_blurry else "BLURRY",
                (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, box_color, 2
            )

        self.display_camera_frame(frame)
        self.after(15, self.update_registration)

    def capture_and_register(self):
        if not self.registering or not self.stream:
            return
            
        grabbed, frame = self.stream.read()
        if not grabbed or frame is None:
            messagebox.showerror("Error", "Failed to capture frame from webcam.")
            return
            
        # Register the single frame manually
        success, msg = self.registrar.register_face_frame(frame)
        if success:
            self.progress_bar.set(1.0)
            self.lbl_status.configure(text=f"Status: {msg}", text_color=self.controller.COLOR_GREEN)
            self.update()
            
            # Stop the camera and show success popup
            self.stop_camera()
            messagebox.showinfo("Success", msg)
            
            # Clear text fields
            self.ent_id.delete(0, tk.END)
            self.ent_name.delete(0, tk.END)
        else:
            self.lbl_status.configure(text=f"Status: {msg}", text_color=self.controller.COLOR_RED)
            messagebox.showwarning("Registration Failed", msg)

    def display_camera_frame(self, frame):
        # Resize frame to viewport
        h, w, _ = frame.shape
        target_h = 320
        target_w = int(w * (target_h / h))
        
        frame_resized = cv2.resize(frame, (target_w, target_h))
        rgb_img = cv2.cvtColor(frame_resized, cv2.COLOR_BGR2RGB)
        
        pil_img = Image.fromarray(rgb_img)
        img_tk = ImageTk.PhotoImage(image=pil_img)
        
        self.lbl_cam_canvas.configure(image=img_tk, text="")
        self.lbl_cam_canvas.image = img_tk

    def stop_camera(self):
        self.registering = False
        if self.stream:
            self.stream.stop()
            self.stream = None
            
        self.lbl_cam_canvas.configure(image="", text="Camera Stream Off\n\nEnter details and click 'Start Camera' to begin.")
        self.lbl_status.configure(text="Status: Idle", text_color="#9fb3c8")
        self.progress_bar.set(0.0)
        
        # Restore inputs and buttons
        self.ent_id.configure(state="normal")
        self.ent_name.configure(state="normal")
        self.btn_submit.configure(state="normal")
        self.btn_capture.configure(state="disabled")
        self.btn_cancel.configure(state="disabled")


class VerifyFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color=controller.BG_DARK, corner_radius=0)
        self.controller = controller
        
        self.liveness_detector = liveness.LivenessDetector()
        self.face_recognizer = None
        self.stream = None
        self.verifying = False
        
        # State tracking for face recognition throttling
        self.recognition_frame_counter = 0
        self.last_user_id = "UNKNOWN"
        self.last_user_name = "Unknown"
        self.last_confidence = 0.0
        self.last_is_match = False
        
        # Layout Division (Left: Controls & Panel, Right: Live view)
        self.grid_columnconfigure(0, weight=2)
        self.grid_columnconfigure(1, weight=3)
        self.grid_rowconfigure(0, weight=1)

        self.left_pane = ctk.CTkFrame(self, fg_color=controller.BG_CARD, corner_radius=12)
        self.left_pane.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")

        self.right_pane = ctk.CTkFrame(self, fg_color="#102a43", corner_radius=12)
        self.right_pane.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")

        self.setup_left_panel()
        self.setup_right_panel()

    def setup_left_panel(self):
        # Header title
        lbl = ctk.CTkLabel(
            self.left_pane, text="Verify Identity", 
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=self.controller.ACCENT_GOLD
        )
        lbl.pack(anchor="w", padx=20, pady=(20, 10))

        desc = ctk.CTkLabel(
            self.left_pane, 
            text="Matches face templates and checks physical blink liveness simultaneously.",
            font=ctk.CTkFont(size=12), text_color="#8d99ae", justify="left", wraplength=200
        )
        desc.pack(anchor="w", padx=20, pady=(0, 20))

        # Action Buttons
        self.btn_action = ctk.CTkButton(
            self.left_pane, text="Start Verification",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=self.controller.ACCENT_GOLD, hover_color="#d69b5c", text_color="#1b263b",
            command=self.toggle_verification
        )
        self.btn_action.pack(anchor="w", padx=20, pady=15)

        # Status Cards Display Area
        self.card_details = ctk.CTkFrame(self.left_pane, fg_color="#0b132b", corner_radius=8, width=220)
        self.card_details.pack(anchor="w", fill="x", padx=20, pady=10)
        
        # Details inside Card
        self.lbl_timer = ctk.CTkLabel(self.card_details, text="Time Remaining: --", font=ctk.CTkFont(size=13, weight="bold"), text_color="#e0e1dd")
        self.lbl_timer.pack(anchor="w", padx=15, pady=(10, 5))

        self.lbl_match_name = ctk.CTkLabel(self.card_details, text="Name: --", font=ctk.CTkFont(size=13, weight="bold"), text_color="#e0e1dd")
        self.lbl_match_name.pack(anchor="w", padx=15, pady=5)

        self.lbl_match_conf = ctk.CTkLabel(self.card_details, text="Confidence: --", font=ctk.CTkFont(size=13, weight="bold"), text_color="#e0e1dd")
        self.lbl_match_conf.pack(anchor="w", padx=15, pady=5)

        self.lbl_match_live = ctk.CTkLabel(self.card_details, text="Liveness: --", font=ctk.CTkFont(size=13, weight="bold"), text_color="#e0e1dd")
        self.lbl_match_live.pack(anchor="w", padx=15, pady=5)

        # Final Verification Status Indicator Panel
        self.panel_verdict = ctk.CTkFrame(self.left_pane, fg_color="#1b263b", corner_radius=8)
        self.panel_verdict.pack(anchor="w", fill="x", padx=20, pady=(15, 10))
        
        self.lbl_verdict_title = ctk.CTkLabel(self.panel_verdict, text="VERIFICATION DECISION", font=ctk.CTkFont(size=11, weight="bold"), text_color="#8d99ae")
        self.lbl_verdict_title.pack(pady=(10, 2))
        
        self.lbl_verdict = ctk.CTkLabel(self.panel_verdict, text="STANDBY", font=ctk.CTkFont(size=18, weight="bold"), text_color="#9fb3c8")
        self.lbl_verdict.pack(pady=(0, 15))

    def setup_right_panel(self):
        self.right_pane.grid_rowconfigure(1, weight=1)
        self.right_pane.grid_columnconfigure(0, weight=1)

        self.lbl_cam_title = ctk.CTkLabel(
            self.right_pane, text="VERIFICATION PORT",
            font=ctk.CTkFont(size=14, weight="bold"), text_color=self.controller.TEXT_LIGHT
        )
        self.lbl_cam_title.grid(row=0, column=0, pady=(15, 5))

        # Camera viewport canvas placeholder label
        self.lbl_cam_canvas = ctk.CTkLabel(
            self.right_pane, text="Camera Stream Off\n\nClick 'Start Verification' to open verification portal.",
            font=ctk.CTkFont(size=14), fg_color="#0b132b", corner_radius=8
        )
        self.lbl_cam_canvas.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")

        # Quick guides
        self.lbl_guide = ctk.CTkLabel(
            self.right_pane, text="Guidance: Center your face in the feed and blink to complete identification.",
            font=ctk.CTkFont(size=12), text_color="#8d99ae"
        )
        self.lbl_guide.grid(row=2, column=0, pady=(5, 15))

    def on_show(self):
        # Reload registered users on tab entry
        self.face_recognizer = recognize_user.FaceRecognizer()

    def toggle_verification(self):
        if self.verifying:
            self.stop_camera()
        else:
            self.start_verification_session()

    def start_verification_session(self):
        # Initialize recognizer
        self.face_recognizer = recognize_user.FaceRecognizer()
        if not self.face_recognizer.known_face_encodings:
            messagebox.showwarning("No Enrolled Profiles", "Cannot perform verification. There are no users registered in the system.")
            return

        # Attempt to launch camera
        try:
            self.stream = VideoStream(src=0).start()
        except Exception as e:
            messagebox.showerror("Camera Error", f"Failed to access camera: {e}")
            return

        self.liveness_detector.reset()
        self.verifying = True
        
        # State resetting
        self.recognition_frame_counter = 0
        self.last_user_id = "UNKNOWN"
        self.last_user_name = "Unknown"
        self.last_confidence = 0.0
        self.last_is_match = False
        
        # Timer tracking
        self.time_limit = 12.0 # 12 seconds session limit
        self.start_time = time.time()

        self.btn_action.configure(text="Cancel Process", fg_color="#e63946", hover_color="#c1121f", text_color="#ffffff")
        self.panel_verdict.configure(fg_color="#102a43")
        self.lbl_verdict.configure(text="ANALYZING...", text_color="#f5a623")

        # Kick off verification cycle
        self.update_verification()

    def update_verification(self):
        if not self.verifying:
            return

        grabbed, frame = self.stream.read()
        if not grabbed or frame is None:
            self.after(15, self.update_verification)
            return

        # Calc elapsed and time left
        elapsed = time.time() - self.start_time
        time_left = max(0.0, self.time_limit - elapsed)
        self.lbl_timer.configure(text=f"Time Remaining: {time_left:.1f}s")

        h, w, _ = frame.shape

        # 1. BGR -> RGB Convert for face_recognition
        if len(frame.shape) == 2:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2RGB)
        elif frame.shape[2] == 4:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB)
        else:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame = np.ascontiguousarray(rgb_frame.astype(np.uint8))

        # 2. Downscale by 4x for super fast detection
        small_frame = cv2.resize(rgb_frame, (0, 0), fx=0.25, fy=0.25)
        small_frame = np.ascontiguousarray(small_frame.astype(np.uint8))
        face_locations = face_recognition.face_locations(small_frame)

        face_detected = len(face_locations) > 0
        liveness_passed = False
        ear = 0.0
        eye_points = []

        if face_detected:
            # Scale coordinates back up to full resolution
            top, right, bottom, left = face_locations[0]
            face_loc_original = (top * 4, right * 4, bottom * 4, left * 4)

            # 3. Run Liveness Detection ONLY on the detected face box of the full-resolution frame
            liveness_passed, ear, eye_points = self.liveness_detector.process_frame(frame, face_loc_original)

            # Draw eye contours (landmarks) directly on frame
            for pt in eye_points:
                cv2.circle(frame, pt, 2, (0, 255, 255), -1) # Yellow dots on eyes

            # 4. Throttle face recognition (every 4 frames) to prevent processing lag
            if self.recognition_frame_counter % 4 == 0:
                user_id, user_name, confidence, is_match = self.face_recognizer.recognize_face(
                    rgb_frame, face_loc_original
                )
                self.last_user_id = user_id
                self.last_user_name = user_name
                self.last_confidence = confidence
                self.last_is_match = is_match

            self.recognition_frame_counter += 1

            # Bounding box color coding
            # Green if user matches AND blink liveness is passed
            # Gold if user matches but waiting for liveness
            # Red/Orange if unknown user
            if self.last_is_match:
                box_color = (0, 255, 0) if liveness_passed else (245, 166, 35) # BGR
            else:
                box_color = (0, 0, 255)

            # Draw face box
            t, r, b, l = face_loc_original
            cv2.rectangle(frame, (l, t), (r, b), box_color, 2)

            # Label box on frame
            label_text = f"{self.last_user_name} ({self.last_confidence:.1f}%)" if self.last_is_match else "Unknown"
            cv2.putText(
                frame, label_text, (l, t - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, box_color, 2
            )
        else:
            # Reset recognized user and liveness state immediately if face goes away!
            # This is a critical accuracy and security fix.
            self.last_user_id = "UNKNOWN"
            self.last_user_name = "Unknown"
            self.last_confidence = 0.0
            self.last_is_match = False
            self.liveness_detector.reset()

        # Update GUI widgets with details
        if face_detected:
            self.lbl_match_name.configure(text=f"Name: {self.last_user_name}")
            self.lbl_match_conf.configure(text=f"Confidence: {self.last_confidence:.1f}%")
        else:
            self.lbl_match_name.configure(text="Name: Searching...")
            self.lbl_match_conf.configure(text="Confidence: --")

        if liveness_passed:
            self.lbl_match_live.configure(text="Liveness: Passed", text_color=self.controller.COLOR_GREEN)
        else:
            self.lbl_match_live.configure(text="Liveness: Failed (Blink!)", text_color="#f5a623")

        # 5. Decision Matrix Evaluation
        # Face Match | Liveness | Verdict
        if self.last_is_match and liveness_passed:
            # 1. VERIFIED (Successful path)
            self.lbl_verdict.configure(text="VERIFIED", text_color="#ffffff")
            self.panel_verdict.configure(fg_color=self.controller.COLOR_GREEN)
            
            # Log verification
            logger.log_verification_event(
                self.last_user_id, self.last_user_name, self.last_confidence, True, "VERIFIED"
            )
            
            # Refresh layout and play visual pause
            self.display_camera_frame(frame)
            self.update()
            time.sleep(1.5) # Quick pause to show completion
            
            self.stop_camera()
            messagebox.showinfo("Access Granted", f"User '{self.last_user_name}' successfully verified!")
            return
            
        elif not self.last_is_match and liveness_passed and face_detected:
            # 2. UNKNOWN USER (Completed path, but fail match)
            self.lbl_verdict.configure(text="UNKNOWN USER", text_color="#ffffff")
            self.panel_verdict.configure(fg_color=self.controller.COLOR_RED)
            
            logger.log_verification_event(
                "UNKNOWN", "Unknown", self.last_confidence, True, "UNKNOWN USER"
            )
            
            self.display_camera_frame(frame)
            self.update()
            time.sleep(1.5)
            
            self.stop_camera()
            messagebox.showwarning("Access Denied", "Identity verification failed: Unknown user.")
            return

        # Check Timeout Path
        if time_left <= 0:
            # Timer expired. Assess current evaluation details
            self.stop_camera()
            
            verdict_result = "REJECTED"
            reason = "Liveness timeout" if self.last_is_match else "Unrecognized facial signature"
            
            logger.log_verification_event(
                self.last_user_id, self.last_user_name, self.last_confidence, liveness_passed, "REJECTED"
            )
            
            self.panel_verdict.configure(fg_color=self.controller.COLOR_RED)
            self.lbl_verdict.configure(text="REJECTED", text_color="#ffffff")
            
            messagebox.showerror("Verification Failed", f"User identity rejected: {reason}.")
            return

        # Update Live Preview
        self.display_camera_frame(frame)

        # Loop callback
        self.after(15, self.update_verification)

    def display_camera_frame(self, frame):
        # Resize frame to viewport
        h, w, _ = frame.shape
        target_h = 320
        target_w = int(w * (target_h / h))
        
        frame_resized = cv2.resize(frame, (target_w, target_h))
        rgb_img = cv2.cvtColor(frame_resized, cv2.COLOR_BGR2RGB)
        
        pil_img = Image.fromarray(rgb_img)
        img_tk = ImageTk.PhotoImage(image=pil_img)
        
        self.lbl_cam_canvas.configure(image=img_tk, text="")
        self.lbl_cam_canvas.image = img_tk

    def stop_camera(self):
        self.verifying = False
        if self.stream:
            self.stream.stop()
            self.stream = None
            
        self.lbl_cam_canvas.configure(image="", text="Camera Stream Off\n\nClick 'Start Verification' to open verification portal.")
        self.btn_action.configure(text="Start Verification", fg_color=self.controller.ACCENT_GOLD, hover_color="#d69b5c", text_color="#1b263b")
        
        # Reset card labels
        self.lbl_timer.configure(text="Time Remaining: --")
        self.lbl_match_name.configure(text="Name: --")
        self.lbl_match_conf.configure(text="Confidence: --")
        self.lbl_match_live.configure(text="Liveness: --", text_color="#e0e1dd")
        self.panel_verdict.configure(fg_color="#1b263b")
        self.lbl_verdict.configure(text="STANDBY", text_color="#9fb3c8")


class LogsFrame(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color=controller.BG_DARK, corner_radius=0)
        self.controller = controller

        # Grid configure
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header Title
        self.lbl_title = ctk.CTkLabel(
            self, text="Verification Logs",
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color=controller.TEXT_LIGHT
        )
        self.lbl_title.grid(row=0, column=0, padx=15, pady=(15, 5), sticky="w")

        # Top Bar: Actions
        self.top_bar = ctk.CTkFrame(self, fg_color="transparent")
        self.top_bar.grid(row=1, column=0, padx=15, pady=10, sticky="ew")
        
        self.lbl_sub = ctk.CTkLabel(
            self.top_bar, text="Event audit logs captured offline during verifications.",
            font=ctk.CTkFont(size=12), text_color="#8d99ae"
        )
        self.lbl_sub.pack(side="left", padx=5)

        self.btn_refresh = ctk.CTkButton(
            self.top_bar, text="Refresh Logs",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=controller.ACCENT_BLUE, hover_color="#5c677d", width=100,
            command=self.load_logs_data
        )
        self.btn_refresh.pack(side="right", padx=5)

        # Scrollable table container
        self.table_container = ctk.CTkScrollableFrame(self, fg_color=controller.BG_CARD, corner_radius=10)
        self.table_container.grid(row=2, column=0, padx=15, pady=(0, 20), sticky="nsew")
        
        # Configure columns inside scrollable container
        self.table_container.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1)

    def on_show(self):
        self.load_logs_data()

    def load_logs_data(self):
        # Clear existing widgets in scrollable frame
        for child in self.table_container.winfo_children():
            child.destroy()

        # Fetch logs from DB
        try:
            logs = database.get_verification_logs()
        except Exception as e:
            messagebox.showerror("Database Error", f"Could not read logs: {e}")
            return

        # Table Header Row
        headers = ["ID", "User Name", "Confidence", "Liveness", "Result", "Timestamp"]
        for col_idx, text in enumerate(headers):
            lbl_hdr = ctk.CTkLabel(
                self.table_container, text=text,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=self.controller.ACCENT_GOLD,
                anchor="center",
                pady=10
            )
            lbl_hdr.grid(row=0, column=col_idx, padx=5, sticky="ew")

        # Horizontal separator
        sep = ctk.CTkFrame(self.table_container, height=2, fg_color=self.controller.ACCENT_GOLD)
        sep.grid(row=1, column=0, columnspan=6, sticky="ew", pady=(0, 5))

        if not logs:
            lbl_empty = ctk.CTkLabel(
                self.table_container, text="No verification attempts logged yet.",
                font=ctk.CTkFont(size=13, slant="italic"), text_color="#8d99ae"
            )
            lbl_empty.grid(row=2, column=0, columnspan=6, pady=30)
            return

        # Add data rows
        for row_idx, data in enumerate(logs, start=2):
            log_id, user_name, confidence, liveness_res, verdict, timestamp = data
            
            # Formatting values
            conf_str = f"{confidence:.1f}%"
            time_parsed = timestamp
            try:
                # Format timestamp string nicely
                dt = datetime.fromisoformat(timestamp)
                time_parsed = dt.strftime("%b %d, %Y %I:%M:%S %p")
            except Exception:
                pass

            # Shading alternating rows for premium datagrid view
            row_bg = "#23395b" if row_idx % 2 == 0 else "transparent"
            row_frame = ctk.CTkFrame(self.table_container, fg_color=row_bg, corner_radius=4)
            row_frame.grid(row=row_idx, column=0, columnspan=6, sticky="ew", pady=2)
            row_frame.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1)

            # Columns
            lbl_id = ctk.CTkLabel(row_frame, text=str(log_id), font=ctk.CTkFont(size=12), text_color="#e0e1dd")
            lbl_id.grid(row=0, column=0, padx=5, pady=5)

            lbl_name = ctk.CTkLabel(row_frame, text=user_name, font=ctk.CTkFont(size=12, weight="bold"), text_color="#e0e1dd")
            lbl_name.grid(row=0, column=1, padx=5, pady=5)

            lbl_conf = ctk.CTkLabel(row_frame, text=conf_str, font=ctk.CTkFont(size=12), text_color="#e0e1dd")
            lbl_conf.grid(row=0, column=2, padx=5, pady=5)

            lbl_live = ctk.CTkLabel(row_frame, text=liveness_res, font=ctk.CTkFont(size=12), text_color="#e0e1dd")
            lbl_live.grid(row=0, column=3, padx=5, pady=5)

            # Style result color
            res_color = self.controller.COLOR_GREEN if verdict == "VERIFIED" else (
                "#f5a623" if verdict == "UNKNOWN USER" else self.controller.COLOR_RED
            )
            lbl_res = ctk.CTkLabel(row_frame, text=verdict, font=ctk.CTkFont(size=12, weight="bold"), text_color=res_color)
            lbl_res.grid(row=0, column=4, padx=5, pady=5)

            lbl_time = ctk.CTkLabel(row_frame, text=time_parsed, font=ctk.CTkFont(size=11), text_color="#9fb3c8")
            lbl_time.grid(row=0, column=5, padx=5, pady=5)


if __name__ == "__main__":
    # Create app directories if they do not exist
    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'exports'), exist_ok=True)
    
    app = App()
    app.mainloop()
