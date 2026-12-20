# Streamer Camera Control

A Windows application that allows you to control your computer using gestures recognized via a webcam. Features include hand tracking, optional face recognition, a real-time preview, gesture-to-action mapping, and the ability to execute custom scripts.

## System Requirements

- Windows 10 (version 22H2 recommended) or Windows 11 (64-bit versions).
- Python 3.12 x64 (if Python 3.12 is not already installed, the installer will attempt to install it automatically using Winget).
- A webcam.

## Installation and Launch

1. Download the archive and extract its contents into a folder.
2. Run the `INSTALL.bat` file and wait for the setup process to complete (this will take 1–2 minutes).
3. Restart your computer (if necessary).
4. Launch the application using the shortcut or the `START.vbs` file.

## Custom Scripts

The application supports files with the following extensions: `.ahk`, `.exe`, `.bat`, and `.cmd`. You can add files via the selection dialog or simply by dragging and dropping them into the **My scripts** list. To run `.ahk` scripts, you must have AutoHotkey installed or have the file associations correctly configured in your system. ## Troubleshooting

- **Unable to open the physical camera:** Close other applications that might be using the webcam, check your Windows privacy/permission settings, or try changing the camera index.
- Do not extract the project into a folder path that contains Cyrillic characters or special symbols.

## Virtual Camera (OBS / Discord / Zoom)

1. The project includes the Unity Capture driver (a DirectShow filter), which is registered in the Windows system under the name **Streamer Camera Control**. When you run `INSTALL.bat` for the first time, the program will install the necessary Python dependencies and request administrator privileges to register the virtual camera. If a User Account Control (UAC) prompt appears, please grant permission to proceed with the installation. After installation, restart OBS, Discord, and any other applications so they can refresh their list of available cameras.

2. In OBS, add a **Video Capture Device** source and select **Streamer Camera Control**. Select the same device in Discord or Zoom. Note that the application itself will use your physical webcam. Do not use the "OBS Virtual Camera" feature to capture the output from Streamer Camera Control; "OBS Virtual Camera" is intended for sending an OBS scene to other applications.
